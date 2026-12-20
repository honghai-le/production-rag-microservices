"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_another_users_handle_is_not_found() -> None: ...


def test_an_idle_session_is_stopped_and_reported_as_not_found() -> None: ...


def test_a_tab_that_drifted_to_an_unlisted_site_between_calls_is_cleared() -> None: ...


def test_a_redirect_to_an_unlisted_site_is_cleared_and_refused() -> None: ...


def test_a_host_resolving_to_a_private_address_is_refused() -> None: ...


def test_refs_are_dropped_when_the_action_loads_another_page() -> None: ...


def test_the_result_reports_the_page_after_the_final_check() -> None: ...
