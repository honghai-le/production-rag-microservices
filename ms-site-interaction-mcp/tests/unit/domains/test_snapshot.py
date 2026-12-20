"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_actionable_elements_get_refs_in_document_order() -> None: ...


def test_elements_with_the_same_role_and_name_get_increasing_positions() -> None: ...


def test_unnamed_elements_keep_their_inline_text_for_the_guards() -> None: ...


def test_refs_of_lines_cut_from_the_text_are_kept_for_browser_find() -> None: ...


def test_refs_stop_at_max_refs() -> None: ...


def test_find_puts_lines_with_refs_first() -> None: ...
