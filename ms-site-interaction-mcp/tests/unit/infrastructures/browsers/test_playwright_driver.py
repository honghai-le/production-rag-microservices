"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_navigation_requests_blocked_by_the_guard_are_aborted() -> None: ...


def test_subresource_requests_are_not_checked_by_the_guard() -> None: ...


def test_a_ref_with_fewer_matches_than_its_position_is_stale() -> None: ...


def test_pop_ups_become_the_active_tab() -> None: ...


def test_dialogs_are_dismissed_unless_an_answer_was_armed() -> None: ...
