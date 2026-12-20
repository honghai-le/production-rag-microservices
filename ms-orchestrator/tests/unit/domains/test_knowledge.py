"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_coverage_of_sufficient_matched_and_nothing() -> None: ...


def test_clean_queries_drops_empty_and_duplicates_by_normalized_text() -> None: ...


def test_probe_reason_is_added_to_search_decisions_only() -> None: ...


def test_probe_reason_is_the_worst_coverage_of_the_decisions_own_queries() -> None: ...


def test_probe_reason_is_not_added_when_no_query_was_looked_up() -> None: ...
