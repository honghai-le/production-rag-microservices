"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_an_unlisted_first_page_is_refused_before_a_browser_starts() -> None: ...


def test_the_per_user_limit_counts_only_live_sessions() -> None: ...


def test_a_failed_first_navigation_stops_the_new_browser() -> None: ...


def test_closing_an_unknown_handle_is_not_an_error() -> None: ...
