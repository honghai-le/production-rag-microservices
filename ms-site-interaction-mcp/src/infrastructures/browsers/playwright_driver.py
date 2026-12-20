"""PageDriver on a Playwright browser context: used by both the AgentCore and the local adapter.

While attached it guards navigation and records what the page does:
- every navigation request (any frame, pop-ups too) goes through the guard and is aborted when the
  guard says no. Playwright routes every request of the context through this process to do it,
  which costs a little latency per request; the browser's network allowlist is the hard limit;
- dialogs are answered as the session's pending answer says (dismissed by default), and recorded;
- pop-ups become the active tab;
- console messages and responses are kept when the devtools tools are on.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from playwright.async_api import BrowserContext, ConsoleMessage, Dialog, Locator, Page, Response, Route
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from src.applications.errors import BrowserError, InvalidInputError, StaleRefError
from src.applications.ports import CallEvents, ConnectOptions
from src.domains import DialogAction, ElementRef, PendingDialog, Tab

MAX_EVENT_CHARS = 300

# The submit button of the form that holds an element (or the focused element): its label is guarded
# like a click on it when Enter submits the form.
_SUBMIT_LABEL_JS = """
(node) => {
  node = node || document.activeElement;
  const form = node && (node.form || (node.closest && node.closest('form')));
  if (!form) return null;
  const button = form.querySelector('button[type=submit], input[type=submit], button:not([type])');
  if (!button) return null;
  return (button.getAttribute('aria-label') || button.innerText || button.value || '').trim() || null;
}
"""
# Role and label of the element under a point, for clicks by coordinates.
_ELEMENT_AT_JS = """
([x, y]) => {
  let node = document.elementFromPoint(x, y);
  if (!node) return ['', ''];
  node = node.closest('a, button, input, select, textarea, [role]') || node;
  const tag = node.tagName.toLowerCase();
  const role = node.getAttribute('role') || ({a: 'link', button: 'button', select: 'combobox',
    textarea: 'textbox'}[tag]) || (tag === 'input' ? (node.type === 'submit' ? 'button' : 'textbox') : tag);
  const label = node.getAttribute('aria-label') || node.innerText || node.value || node.title || '';
  return [role, label.trim().slice(0, 200)];
}
"""


def _short(exc: BaseException) -> str:
    """The first line of a Playwright error, without call logs or page content."""
    return str(exc).strip().splitlines()[0][:200] if str(exc).strip() else type(exc).__name__


class PlaywrightDriver:
    def __init__(
        self,
        context: BrowserContext,
        options: ConnectOptions,
        *,
        action_timeout_seconds: float,
        navigation_timeout_seconds: float,
        max_events: int,
    ) -> None:
        self._context = context
        self._options = options
        self._action_ms = action_timeout_seconds * 1000
        self._navigation_ms = navigation_timeout_seconds * 1000
        self._max_events = max_events
        self._pending = options.pending_dialog
        self._active = 0
        self.events = CallEvents()

    # -- attach / detach --------------------------------------------------------------------------

    async def attach(self) -> None:
        if not self._context.pages:
            await self._context.new_page()
        self._active = min(max(self._options.active_tab, 0), len(self._context.pages) - 1)
        await self._context.route("**/*", self._route)
        self._context.on("page", self._on_page)
        for page in self._context.pages:
            self._watch(page)

    async def detach(self) -> None:
        self._context.remove_listener("page", self._on_page)
        for page in self._context.pages:
            self._unwatch(page)
        try:
            await self._context.unroute_all(behavior="ignoreErrors")
        except PlaywrightError:
            pass  # the connection is going away anyway

    def _watch(self, page: Page) -> None:
        page.on("dialog", self._on_dialog)
        if self._options.collect_devtools:
            page.on("console", self._on_console)
            page.on("response", self._on_response)

    def _unwatch(self, page: Page) -> None:
        page.remove_listener("dialog", self._on_dialog)
        if self._options.collect_devtools:
            page.remove_listener("console", self._on_console)
            page.remove_listener("response", self._on_response)

    async def _route(self, route: Route) -> None:
        request = route.request
        if request.is_navigation_request():
            reason = await self._options.guard(request.url)
            if reason:
                self.events.blocked.append(reason)
                await route.abort("blockedbyclient")
                return
        await route.continue_()

    def _on_page(self, page: Page) -> None:
        self._watch(page)
        self.events.new_tabs += 1
        self._active = len(self._context.pages) - 1

    async def _on_dialog(self, dialog: Dialog) -> None:
        pending = self._pending
        if pending.action is DialogAction.ACCEPT:
            await dialog.accept(pending.prompt_text or "") if dialog.type == "prompt" else await dialog.accept()
        else:
            await dialog.dismiss()
        self._pending = PendingDialog()  # an armed answer is used once
        verb = "accepted" if pending.action is DialogAction.ACCEPT else "dismissed"
        self.events.dialog = f"{dialog.type}: {dialog.message[:MAX_EVENT_CHARS]} ({verb})"

    def _on_console(self, message: ConsoleMessage) -> None:
        self._keep(self.events.console, f"{message.type}: {message.text}")

    def _on_response(self, response: Response) -> None:
        self._keep(self.events.network, f"{response.status} {response.request.method} {response.url}")

    def _keep(self, events: list[str], line: str) -> None:
        events.append(line[:MAX_EVENT_CHARS])
        del events[: -self._max_events]

    # -- tabs and pages ---------------------------------------------------------------------------

    @property
    def active_index(self) -> int:
        return self._active

    @property
    def pending_dialog(self) -> PendingDialog:
        return self._pending

    def _page(self) -> Page:
        pages = self._context.pages
        if not pages:
            raise BrowserError("The browser has no open tab.")
        self._active = min(self._active, len(pages) - 1)
        return pages[self._active]

    async def tabs(self) -> tuple[Tab, ...]:
        tabs = []
        for index, page in enumerate(self._context.pages):
            title = await self._safe(page.title(), default="")
            tabs.append(Tab(index=index, url=page.url, title=title, active=index == self._active))
        return tuple(tabs)

    async def select_tab(self, index: int) -> None:
        self._active = index
        await self._call(self._page().bring_to_front())

    async def new_tab(self) -> int:
        page = await self._call(self._context.new_page())
        self.events.new_tabs -= 1  # opened by the agent, not by the page
        self._active = self._context.pages.index(page)
        return self._active

    async def close_tab(self, index: int) -> None:
        await self._call(self._context.pages[index].close())
        self._active = min(self._active, len(self._context.pages) - 1)

    async def url(self) -> str:
        return self._page().url

    async def title(self) -> str:
        return await self._safe(self._page().title(), default="")

    async def goto(self, url: str) -> tuple[str, ...]:
        page = self._page()
        response = await self._call(page.goto(url, wait_until="domcontentloaded", timeout=self._navigation_ms))
        chain: list[str] = []
        request = response.request if response else None
        while request is not None:
            chain.append(request.url)
            request = request.redirected_from
        return (*reversed(chain), page.url)

    async def history(self, direction: str) -> None:
        page = self._page()
        move = page.go_back if direction == "back" else page.go_forward
        await self._call(move(wait_until="domcontentloaded", timeout=self._navigation_ms))

    # -- reading ----------------------------------------------------------------------------------

    async def aria_tree(self) -> str:
        return str(await self._call(self._page().locator("body").aria_snapshot(timeout=self._action_ms)))

    async def visible_text(self, target: ElementRef | None) -> str:
        locator = await self._element(target) if target else self._page().locator("body")
        return str(await self._call(locator.inner_text(timeout=self._action_ms)))

    async def screenshot(self, *, full_page: bool, target: ElementRef | None) -> bytes:
        if target:
            locator = await self._element(target)
            return bytes(await self._call(locator.screenshot(type="png", timeout=self._action_ms)))
        return bytes(await self._call(self._page().screenshot(type="png", full_page=full_page)))

    async def field_hints(self, target: ElementRef) -> tuple[str, ...]:
        locator = await self._element(target)
        hints = await self._call(
            locator.evaluate("e => [e.getAttribute('type') || '', e.getAttribute('autocomplete') || '']")
        )
        return tuple(str(hint) for hint in hints if hint)

    async def form_submit_label(self, target: ElementRef | None) -> str | None:
        if target:
            label = await self._call((await self._element(target)).evaluate(_SUBMIT_LABEL_JS))
        else:
            label = await self._call(self._page().evaluate(f"({_SUBMIT_LABEL_JS})(null)"))
        return str(label) if label else None

    async def element_at(self, x: float, y: float) -> tuple[str, str]:
        role, label = await self._call(self._page().evaluate(_ELEMENT_AT_JS, [x, y]))
        return str(role), str(label)

    # -- acting -----------------------------------------------------------------------------------

    async def click(self, target: ElementRef, *, double: bool) -> None:
        locator = await self._element(target)
        action = locator.dblclick(timeout=self._action_ms) if double else locator.click(timeout=self._action_ms)
        await self._call(action)

    async def hover(self, target: ElementRef) -> None:
        await self._call((await self._element(target)).hover(timeout=self._action_ms))

    async def type(self, target: ElementRef, text: str, *, submit: bool) -> None:
        locator = await self._element(target)
        await self._call(locator.fill(text, timeout=self._action_ms))
        if submit:
            await self._call(locator.press("Enter", timeout=self._action_ms))

    async def fill(self, target: ElementRef, value: str) -> None:
        locator = await self._element(target)
        if target.role in {"checkbox", "radio", "switch", "menuitemcheckbox", "menuitemradio"}:
            await self._call(locator.set_checked(value.strip().lower() == "true", timeout=self._action_ms))
        else:
            await self._call(locator.fill(value, timeout=self._action_ms))

    async def select(self, target: ElementRef, values: tuple[str, ...]) -> None:
        # Strings match an option's value or its label.
        await self._call((await self._element(target)).select_option(list(values), timeout=self._action_ms))

    async def press(self, key: str) -> None:
        await self._call(self._page().keyboard.press(key))

    async def wait_for(self, *, text: str | None, text_gone: str | None, seconds: float | None) -> None:
        page = self._page()
        if text:
            await self._call(page.get_by_text(text).first.wait_for(state="visible", timeout=self._navigation_ms))
        if text_gone:
            await self._call(page.get_by_text(text_gone).first.wait_for(state="hidden", timeout=self._navigation_ms))
        if seconds:
            await asyncio.sleep(seconds)

    async def click_at(self, x: float, y: float) -> None:
        await self._call(self._page().mouse.click(x, y))

    async def evaluate(self, expression: str) -> str:
        result = await self._call(self._page().evaluate(expression))
        return result if isinstance(result, str) else json.dumps(result, default=str, ensure_ascii=False)

    async def upload(self, target: ElementRef, paths: tuple[str, ...]) -> None:
        await self._call((await self._element(target)).set_input_files(list(paths), timeout=self._action_ms))

    # -- helpers ----------------------------------------------------------------------------------

    async def _element(self, target: ElementRef) -> Locator:
        page = self._page()
        role: Any = target.role  # Playwright types role as a Literal of ARIA roles
        matches = page.get_by_role(role, name=target.name, exact=True) if target.name else page.get_by_role(role)
        if await self._call(matches.count()) <= target.nth:
            raise StaleRefError(
                f"{target.ref} ({target.describe()}) is no longer on the page. Call browser_snapshot for fresh refs."
            )
        return matches.nth(target.nth)

    async def _call(self, awaitable: Any) -> Any:
        try:
            return await awaitable
        except PlaywrightTimeoutError as exc:
            message = "The page did not respond in time. Check the page with browser_snapshot."
            raise BrowserError(message, cause=exc) from exc
        except PlaywrightError as exc:
            if "strict mode violation" in str(exc):
                message = "The ref matches more than one element. Call browser_snapshot."
                raise InvalidInputError(message, cause=exc) from exc
            raise BrowserError(f"The browser could not do that: {_short(exc)}", cause=exc) from exc

    @staticmethod
    async def _safe(awaitable: Any, *, default: str) -> str:
        try:
            return str(await awaitable)
        except PlaywrightError:
            return default
