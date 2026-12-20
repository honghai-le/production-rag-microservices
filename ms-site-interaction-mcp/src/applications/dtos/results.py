from __future__ import annotations

from dataclasses import dataclass

from src.domains import ElementRef, Guard, PageState


@dataclass(frozen=True)
class Outcome:
    """What a tool call did, in one line, and where the session is now."""

    summary: str
    state: PageState
    notes: tuple[str, ...] = ()  # what else happened: blocked navigations, cleared tabs, pop-ups


@dataclass(frozen=True)
class PageContent:
    """Text read from the page. Untrusted: the presenter labels it as website data."""

    content: str
    truncated: bool
    state: PageState | None  # None when read from the session record, without attaching to the browser
    notes: tuple[str, ...] = ()
    next_offset: int | None = None


@dataclass(frozen=True)
class Screenshot:
    png: bytes
    state: PageState
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConfirmationNeeded:
    """The action is held until the user approves it in their client. Nothing was done yet."""

    guard: Guard
    element: ElementRef
    action: str  # "click", "type", "fill", "select", "press"
    state: PageState

    @property
    def token(self) -> str:
        """Binds an approval to this exact action on this exact element: a different call is asked again."""
        element = self.element
        return f"{self.action}|{element.role}|{element.name}|{element.nth}|{self.state.url}"
