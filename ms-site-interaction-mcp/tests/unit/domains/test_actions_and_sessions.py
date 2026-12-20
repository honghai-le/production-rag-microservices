"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_read_only_sites_allow_links_and_page_tabs_only() -> None: ...


def test_read_only_sites_allow_only_keys_that_move_around() -> None: ...


def test_password_and_payment_autocomplete_hints_mark_a_secret_field() -> None: ...


def test_a_session_expires_at_the_idle_timeout_or_the_cap_whichever_comes_first() -> None: ...


def test_the_record_ttl_is_the_earlier_of_the_two() -> None: ...


def test_urls_differing_only_by_fragment_are_the_same_page() -> None: ...
