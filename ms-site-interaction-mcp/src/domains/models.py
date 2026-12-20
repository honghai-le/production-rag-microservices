"""The browser tools' vocabulary: sessions, element refs, tabs and what an action changed."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class Access(StrEnum):
    """What an agent may do on a site of config/sites.yaml."""

    READ_ONLY = "read_only"  # open and read pages
    INTERACTIVE = "interactive"  # also click, type, select


class SensitiveKind(StrEnum):
    PURCHASE = "purchase"
    SEND_MESSAGE = "send_message"
    ACCOUNT_CHANGE = "account_change"
    ACCEPT_TERMS = "accept_terms"


class GuardMode(StrEnum):
    CONFIRM = "confirm"  # the user approves the step in their client first
    REFUSE = "refuse"  # never done by an agent


class DialogAction(StrEnum):
    ACCEPT = "accept"
    DISMISS = "dismiss"


@dataclass(frozen=True)
class Caller:
    """The signed-in user, from the verified access token. Never from tool arguments."""

    user_id: str
    tenant: str

    @property
    def key(self) -> str:
        """Partition of the user's sessions: a handle is only ever looked up under its owner."""
        return f"{self.tenant}#{self.user_id}"


@dataclass(frozen=True)
class ElementRef:
    """How to find an element again: its role, accessible name and position among equals.

    Refs are resolved by role and name, never by a handle into a live page, so they survive the
    reconnect between two tool calls. A ref that no longer matches anything is stale.
    """

    ref: str  # e1, e2, ... as shown in the last snapshot
    role: str
    name: str  # accessible name; empty for an unnamed element
    nth: int  # position among elements with this role and name; for an unnamed one, among all of its role
    text: str = ""  # inline text shown with an unnamed element; checked by the guards, not used to find it

    @property
    def label(self) -> str:
        """What the user sees on the element: its name, or its text when it has none."""
        return self.name or self.text

    def describe(self) -> str:
        return f'{self.role} "{self.label}"' if self.label else self.role


@dataclass(frozen=True)
class BackendSession:
    """The browser that holds the session's pages: an AgentCore Browser session, or a local context."""

    backend: str  # "agentcore" or "local"
    session_id: str
    browser_identifier: str


@dataclass(frozen=True)
class PendingDialog:
    """How the next JavaScript dialog (alert, confirm, prompt) is answered. Dismissed by default."""

    action: DialogAction = DialogAction.DISMISS
    prompt_text: str | None = None


@dataclass(frozen=True)
class BrowserSession:
    """One open browser, as the session registry stores it. Keyed by (owner, handle)."""

    handle: str  # opaque UUIDv4 returned by browser_open
    owner: str  # Caller.key
    backend: BackendSession
    created_at: datetime
    last_activity: datetime
    expires_at: datetime  # absolute cap; the record's TTL
    active_tab: int = 0
    refs: dict[str, ElementRef] = field(default_factory=dict)  # from the last snapshot of the active tab
    refs_url: str | None = None  # page the refs were taken on; a new page clears them
    pending_dialog: PendingDialog = PendingDialog()
    console: tuple[str, ...] = ()  # last messages seen during tool calls (devtools tag)
    network: tuple[str, ...] = ()  # last requests seen during tool calls (devtools tag)


@dataclass(frozen=True)
class Tab:
    index: int
    url: str
    title: str
    active: bool


@dataclass(frozen=True)
class PageState:
    """Where the session is after a call: returned with every result."""

    url: str
    title: str
    tabs: tuple[Tab, ...]
    dialog: str | None = None  # the message of a dialog that appeared during the call, and how it was answered


@dataclass(frozen=True)
class Snapshot:
    """The active page as an accessibility tree, with a ref on each element an agent can act on."""

    text: str  # what the agent is shown: one element per line, e.g.  - button "Search" [ref=e4]
    full_text: str  # the whole tree, searched by browser_find
    refs: dict[str, ElementRef]
    truncated: bool
