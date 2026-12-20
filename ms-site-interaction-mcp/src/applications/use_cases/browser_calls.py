"""What every browser tool call shares: find the caller's session, check the site policy, attach to
the browser for the length of the call and save what changed.

A tool call goes like this:

1. Load the session by (owner, handle). The owner comes from the verified token, so another user's
   handle is simply not found. An idle or expired session is stopped and reported as not found.
2. Attach to its browser. While attached, every navigation request (a click on a link, a script, a
   pop-up) passes the navigation guard: site policy, then a DNS check of the host.
3. Re-check every tab first: nothing guards a page between two calls, so a tab that moved to a site
   that is not allowed is sent back to a blank page.
4. Run the action. After it (BrowserCall.finish), check the page again and drop the refs if a new
   page loaded; the result reports the state after that check.
5. Save the session: last activity, active tab, refs, the armed dialog answer.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from src.applications.dtos import ConfirmationNeeded
from src.applications.errors import (
    ActionNotAllowedError,
    BrowserError,
    ConfigUnavailableError,
    SessionNotFoundError,
    SiteNotAllowedError,
    StaleRefError,
)
from src.applications.ports import (
    BrowserPort,
    ConnectOptions,
    HostResolverPort,
    NavigationGuard,
    PageDriver,
    SessionStorePort,
    SitePolicySourcePort,
)
from src.domains import (
    Access,
    BrowserSession,
    Caller,
    ElementRef,
    GuardMode,
    PageState,
    SessionLimits,
    SitePolicy,
    is_expired,
    is_public_address,
    is_secret_field,
    same_page,
    touched,
)

logger = logging.getLogger(__name__)

SESSION_GONE = "No open browser with this handle: it was closed or timed out. Open a new one with browser_open."
BLANK = "about:blank"


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class BrowserCall:
    """One tool call attached to one session's browser."""

    session: BrowserSession
    policy: SitePolicy
    driver: PageDriver
    guard: NavigationGuard
    refs: dict[str, ElementRef]
    refs_url: str | None
    notes: list[str] = field(default_factory=list)  # what the call changed besides its action
    settled: bool = False

    async def url(self) -> str:
        return await self.driver.url()

    async def access(self) -> Access | None:
        return self.policy.access_at(await self.driver.url())

    async def host(self) -> str:
        return self.policy.check_url(await self.driver.url()).host or "this page"

    def element(self, ref: str) -> ElementRef:
        element = self.refs.get(ref.strip())
        if element is None:
            raise StaleRefError(
                f"{ref} is not in the last snapshot of this page. Call browser_snapshot for fresh refs."
            )
        return element

    async def state(self) -> PageState:
        return PageState(
            url=await self.driver.url(),
            title=await self.driver.title(),
            tabs=await self.driver.tabs(),
            dialog=self.driver.events.dialog,
        )

    async def finish(self) -> tuple[PageState, tuple[str, ...]]:
        """Check where the action left the page, then report it. Call it last, to build the result."""
        if not self.settled:
            await self._settle()
            self.settled = True
        return await self.state(), tuple(self.notes)

    async def _settle(self) -> None:
        url = await self.driver.url()
        reason = await self.guard(url)
        if reason:
            await self.driver.goto(BLANK)
            self.notes.append(f"The page moved to a site that is not allowed and was cleared. {reason}")
            url = BLANK
        events = self.driver.events
        self.notes.extend(f"Blocked: {blocked}" for blocked in events.blocked)
        if events.new_tabs:
            self.notes.append(f"The page opened {events.new_tabs} new tab(s); the newest is now the active tab.")
        if self.refs and not same_page(self.refs_url, url):
            self.refs, self.refs_url = {}, None

    async def refuse_unless(self, allowed: bool, action: str) -> None:
        if not allowed:
            raise ActionNotAllowedError(
                f"{await self.host()} is read-only: you can open and read its pages and follow links, not {action}."
            )

    async def confirm(self, element: ElementRef, action: str, approved: str | None) -> ConfirmationNeeded | None:
        """None when the action may run; a pending confirmation when the user must approve it first."""
        guard = self.policy.guard_for(element)
        if guard is None:
            return None
        if guard.mode is GuardMode.REFUSE:
            raise ActionNotAllowedError(
                f'"{element.label}" looks like a {guard.kind.value.replace("_", " ")} step, which an assistant never '
                "does. Tell the user and let them do it themselves."
            )
        needed = ConfirmationNeeded(guard=guard, element=element, action=action, state=await self.state())
        return None if approved == needed.token else needed

    async def protect_field(self, element: ElementRef) -> None:
        if self.policy.is_protected_field(element) or is_secret_field(await self.driver.field_hints(element)):
            raise ActionNotAllowedError(
                f"{element.describe()} takes a password, a code or a payment detail. Ask the user to enter it "
                "themselves; never ask them to tell it to you."
            )

    async def goto(self, url: str) -> None:
        """Open url in the active tab. Every hop of a redirect must be allowed too."""
        reason = await self.guard(url)
        if reason:
            raise SiteNotAllowedError(reason)
        try:
            chain = await self.driver.goto(url)
        except BrowserError:
            if self.driver.events.blocked:
                raise SiteNotAllowedError(self.driver.events.blocked[-1]) from None
            raise
        for hop in chain:
            reason = await self.guard(hop)
            if reason:
                await self.driver.goto(BLANK)
                raise SiteNotAllowedError(f"The page redirected to a site that is not allowed. {reason}")


class BrowserCalls:
    def __init__(
        self,
        *,
        browser: BrowserPort,
        store: SessionStorePort,
        policy_source: SitePolicySourcePort,
        resolver: HostResolverPort,
        limits: SessionLimits,
        collect_devtools: bool,
        max_events: int,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.browser = browser
        self.store = store
        self._policy_source = policy_source
        self._resolver = resolver
        self.limits = limits
        self._collect_devtools = collect_devtools
        self._max_events = max_events
        self.clock = clock

    async def policy(self) -> SitePolicy:
        policy = await self._policy_source.current()
        if policy is None:
            raise ConfigUnavailableError("The list of allowed sites is not available. Try again in a minute.")
        return policy

    def guard_for(self, policy: SitePolicy) -> NavigationGuard:
        """Site policy first, then the host's DNS answer: no private, loopback or metadata addresses."""
        answers: dict[str, str | None] = {}  # one lookup per host per call

        async def guard(url: str) -> str | None:
            verdict = policy.check_url(url)
            if not verdict.allowed or not verdict.host:
                return verdict.reason or None
            if verdict.host not in answers:
                addresses = await self._resolver.resolve(verdict.host)
                if not addresses:
                    answers[verdict.host] = f"{verdict.host} does not resolve."
                elif not all(is_public_address(address) for address in addresses):
                    answers[verdict.host] = f"{verdict.host} resolves to a private or internal address."
                else:
                    answers[verdict.host] = None
            return answers[verdict.host]

        return guard

    async def load(self, caller: Caller, handle: str) -> BrowserSession:
        session = await self.store.get(caller.key, handle.strip())
        if session is None:
            raise SessionNotFoundError(SESSION_GONE)
        if is_expired(session, now=self.clock(), limits=self.limits):
            await self.end(session)
            raise SessionNotFoundError(SESSION_GONE)
        return session

    async def end(self, session: BrowserSession) -> None:
        """Stop the browser and forget the session. A failure to stop is logged: the browser times out anyway."""
        try:
            await self.browser.stop(session.backend)
        except Exception:
            logger.exception("Stopping browser session %s failed", session.backend.session_id)
        await self.store.delete(session.owner, session.handle)

    @asynccontextmanager
    async def attach(self, caller: Caller, handle: str) -> AsyncIterator[BrowserCall]:
        policy = await self.policy()
        session = await self.load(caller, handle)
        guard = self.guard_for(policy)
        options = ConnectOptions(
            active_tab=session.active_tab,
            pending_dialog=session.pending_dialog,
            guard=guard,
            collect_devtools=self._collect_devtools,
        )
        async with self.browser.connect(session.backend, options) as driver:
            call = BrowserCall(
                session=session, policy=policy, driver=driver, guard=guard, refs=dict(session.refs),
                refs_url=session.refs_url,
            )
            await self._recheck_tabs(call)
            yield call
            await call.finish()
            await self.store.put(self._updated(call))

    async def _recheck_tabs(self, call: BrowserCall) -> None:
        for tab in await call.driver.tabs():
            reason = await call.guard(tab.url)
            if reason:
                await call.driver.select_tab(tab.index)
                await call.driver.goto(BLANK)
                call.notes.append(f"Tab {tab.index} had moved to a site that is not allowed and was cleared. {reason}")
        await call.driver.select_tab(min(call.session.active_tab, len(await call.driver.tabs()) - 1))

    def _updated(self, call: BrowserCall) -> BrowserSession:
        events = call.driver.events
        session = touched(call.session, now=self.clock())
        return replace(
            session,
            active_tab=call.driver.active_index,
            refs=call.refs,
            refs_url=call.refs_url,
            pending_dialog=call.driver.pending_dialog,
            console=(session.console + tuple(events.console))[-self._max_events :],
            network=(session.network + tuple(events.network))[-self._max_events :],
        )
