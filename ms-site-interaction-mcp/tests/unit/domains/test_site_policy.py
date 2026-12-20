"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_most_specific_listed_domain_decides_the_access() -> None: ...


def test_subdomains_are_covered_only_when_the_entry_says_so() -> None: ...


def test_lookalike_hosts_such_as_example_com_evil_com_are_not_allowed() -> None: ...


def test_only_http_and_https_urls_are_allowed() -> None: ...


def test_ip_literals_and_urls_with_credentials_are_refused() -> None: ...


def test_private_loopback_link_local_and_metadata_addresses_are_not_public() -> None: ...


def test_refuse_rule_wins_over_confirm_rule_on_the_same_element() -> None: ...


def test_phrases_match_whole_words_only_so_payment_history_is_not_a_purchase() -> None: ...
