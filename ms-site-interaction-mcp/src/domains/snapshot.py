"""Refs on an accessibility snapshot. No I/O: the adapter gives the tree as text, this adds the refs.

The adapter returns the page's accessibility tree in Playwright's ARIA snapshot format, one element
per line:

    - navigation "Main":
      - link "Pricing":
        - /url: /pricing
    - textbox "Search"
    - button "Search"

Each element an agent can act on gets a ref, written after its name (`- button "Search" [ref=e3]`).
A ref is stored as role, name and position among elements with the same role and name, and the
adapter finds it again with a role locator. The tree is read from the accessibility tree only:
no hidden text, no HTML, no attributes an agent did not need.
"""

from __future__ import annotations

import json
import re

from .models import ElementRef, Snapshot
from .text import clip, normalize

# Roles an agent can click, type into or choose from.
ACTIONABLE_ROLES = frozenset(
    {
        "button",
        "checkbox",
        "combobox",
        "link",
        "listbox",
        "menuitem",
        "menuitemcheckbox",
        "menuitemradio",
        "option",
        "radio",
        "searchbox",
        "slider",
        "spinbutton",
        "switch",
        "tab",
        "textbox",
        "treeitem",
    }
)

_LINE = re.compile(r'^(?P<indent>\s*)- (?P<role>[a-z]+)(?: (?P<name>"(?:[^"\\]|\\.)*"))?(?P<rest>.*)$')


def add_refs(tree: str, *, max_chars: int, max_refs: int) -> Snapshot:
    """The tree with a ref on the first max_refs actionable elements, and its text cut to max_chars.

    Refs are numbered over the whole tree and all of them are kept, also those of lines that were cut
    from the text: browser_find shows those lines, and the same page always gets the same numbers.
    """
    lines: list[str] = []
    refs: dict[str, ElementRef] = {}
    seen_named: dict[tuple[str, str], int] = {}
    seen_role: dict[str, int] = {}
    for line in tree.splitlines():
        match = _LINE.match(line)
        if not match or match["role"] not in ACTIONABLE_ROLES or len(refs) >= max_refs:
            lines.append(line)
            continue
        role, raw_name = match["role"], match["name"]
        name = _decode(raw_name)
        # Unnamed elements are found by role and position among all elements of that role.
        index_in_role = seen_role.get(role, 0)
        seen_role[role] = index_in_role + 1
        if name:
            nth = seen_named.get((role, name), 0)
            seen_named[(role, name)] = nth + 1
        else:
            nth = index_in_role
        ref = f"e{len(refs) + 1}"
        inline = match["rest"].split(":", 1)[1].strip() if not name and ":" in match["rest"] else ""
        refs[ref] = ElementRef(ref=ref, role=role, name=name, nth=nth, text=inline)
        named = f" {raw_name}" if raw_name else ""
        lines.append(f"{match['indent']}- {role}{named} [ref={ref}]{match['rest']}")

    full = "\n".join(lines)
    text, truncated = clip(full, max_chars)
    return Snapshot(text=text, full_text=full, refs=refs, truncated=truncated)


def find_lines(snapshot: Snapshot, query: str, *, limit: int) -> list[str]:
    """Lines of the whole tree whose text contains the query, case-insensitive. Lines with a ref come first."""
    needle = normalize(query)
    matches = [line.strip() for line in snapshot.full_text.splitlines() if needle and needle in normalize(line)]
    return sorted(matches, key=lambda line: "[ref=" not in line)[:limit]


def _decode(raw_name: str | None) -> str:
    if not raw_name:
        return ""
    try:
        return str(json.loads(raw_name))
    except ValueError:
        return raw_name.strip('"')
