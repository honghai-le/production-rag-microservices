"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_recall_at_k_counts_only_the_top_k() -> None: ...


def test_reciprocal_rank_is_zero_when_nothing_expected_was_retrieved() -> None: ...


def test_percentile_of_an_empty_list_is_zero() -> None: ...
