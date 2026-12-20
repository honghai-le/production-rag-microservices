"""What each kind of site lets an agent do, and which fields it never types into. No I/O here."""

from __future__ import annotations

from collections.abc import Iterable

from .models import Access, ElementRef

# On a read-only site an agent reads and moves around: it follows links and switches tabs on a
# page, and it never presses buttons, types or submits.
READ_ONLY_CLICK_ROLES = frozenset({"link", "tab"})
READ_ONLY_KEYS = frozenset(
    {
        "ArrowDown",
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "End",
        "Escape",
        "Home",
        "PageDown",
        "PageUp",
        "Shift+Tab",
        "Tab",
    }
)
# Hints a field gives about what it takes (its input type and autocomplete tokens) that mark it as
# a credential or payment field, whatever its label says.
SECRET_FIELD_HINTS = frozenset(
    {
        "password",
        "current-password",
        "new-password",
        "one-time-code",
        "cc-number",
        "cc-csc",
        "cc-exp",
        "cc-exp-month",
        "cc-exp-year",
    }
)
# Keys that submit what is focused: the form's submit button is guarded like a click on it.
SUBMIT_KEYS = frozenset({"Enter", "NumpadEnter"})


def may_click(access: Access | None, element: ElementRef) -> bool:
    return access is not Access.READ_ONLY or element.role in READ_ONLY_CLICK_ROLES


def may_press(access: Access | None, key: str) -> bool:
    return access is not Access.READ_ONLY or key in READ_ONLY_KEYS


def may_change(access: Access | None) -> bool:
    """Type, fill, select, upload or run script: interactive sites only."""
    return access is not Access.READ_ONLY


def is_secret_field(hints: Iterable[str]) -> bool:
    tokens = {token.casefold() for hint in hints for token in hint.split()}
    return bool(tokens & SECRET_FIELD_HINTS)
