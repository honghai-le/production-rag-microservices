from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Protocol

from src.domains import BackendSession, ElementRef, PendingDialog, Tab

# Called for every navigation request the page makes, redirects included: None to let it through,
# or the reason it is blocked.
NavigationGuard = Callable[[str], Awaitable[str | None]]


@dataclass(frozen=True)
class ConnectOptions:
    active_tab: int
    pending_dialog: PendingDialog
    guard: NavigationGuard
    collect_devtools: bool = False  # keep console messages and requests for the devtools tools


@dataclass
class CallEvents:
    """What the page did during one connection, for the result and the devtools tools."""

    dialog: str | None = None  # "confirm: Leave this page? (dismissed)"
    blocked: list[str] = field(default_factory=list)  # navigations the guard stopped, with the reason
    new_tabs: int = 0  # tabs the page opened (pop-ups); the last one becomes the active tab
    console: list[str] = field(default_factory=list)
    network: list[str] = field(default_factory=list)


class PageDriver(Protocol):
    """The pages of one browser session, for the length of one tool call.

    Elements are given as refs (role, name, position) and found again with role locators. Methods
    raise BrowserError for a page or browser failure and StaleRefError when a ref matches nothing.
    """

    events: CallEvents

    @property
    def active_index(self) -> int:
        """Index of the active tab, saved with the session for the next call."""

    @property
    def pending_dialog(self) -> PendingDialog:
        """How the next dialog will be answered: back to the default once a dialog used it."""

    async def tabs(self) -> tuple[Tab, ...]: ...

    async def select_tab(self, index: int) -> None: ...

    async def new_tab(self) -> int: ...

    async def close_tab(self, index: int) -> None: ...

    async def url(self) -> str: ...

    async def title(self) -> str: ...

    async def goto(self, url: str) -> tuple[str, ...]:
        """Open the URL. Returns every URL of the redirect chain, the final one last."""

    async def history(self, direction: str) -> None:
        """Go "back" or "forward"."""

    async def aria_tree(self) -> str:
        """The active page's accessibility tree, in Playwright's ARIA snapshot format."""

    async def visible_text(self, target: ElementRef | None) -> str: ...

    async def screenshot(self, *, full_page: bool, target: ElementRef | None) -> bytes: ...

    async def field_hints(self, target: ElementRef) -> tuple[str, ...]:
        """The field's input type and autocomplete tokens, e.g. ("password", "current-password")."""

    async def form_submit_label(self, target: ElementRef | None) -> str | None:
        """Label of the submit button of the form that holds target (the focused element when None)."""

    async def element_at(self, x: float, y: float) -> tuple[str, str]:
        """Role and label of the element at a point of the viewport."""

    async def click(self, target: ElementRef, *, double: bool) -> None: ...

    async def hover(self, target: ElementRef) -> None: ...

    async def type(self, target: ElementRef, text: str, *, submit: bool) -> None: ...

    async def fill(self, target: ElementRef, value: str) -> None:
        """Set a text field, or check (value "true") or uncheck a checkbox, radio or switch."""

    async def select(self, target: ElementRef, values: tuple[str, ...]) -> None: ...

    async def press(self, key: str) -> None: ...

    async def wait_for(self, *, text: str | None, text_gone: str | None, seconds: float | None) -> None: ...

    async def click_at(self, x: float, y: float) -> None: ...

    async def evaluate(self, expression: str) -> str: ...

    async def upload(self, target: ElementRef, paths: tuple[str, ...]) -> None: ...


class BrowserPort(Protocol):
    """Where browsers run: AgentCore Browser (deployed) or a local Chromium (development)."""

    @property
    def name(self) -> str: ...

    async def start(self, *, timeout_seconds: int) -> BackendSession:
        """A new isolated browser that stops by itself after timeout_seconds."""

    def connect(self, backend: BackendSession, options: ConnectOptions) -> AbstractAsyncContextManager[PageDriver]:
        """Attach to a running browser for one tool call. Leaving the block detaches; the browser keeps running."""

    async def stop(self, backend: BackendSession) -> None:
        """Stop the browser. Stopping one that already stopped is not an error."""
