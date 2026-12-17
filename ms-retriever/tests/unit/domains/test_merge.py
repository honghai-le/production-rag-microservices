"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_takes_the_best_of_each_query_in_turn() -> None: ...


def test_a_passage_found_for_several_queries_appears_once_with_every_query() -> None: ...


def test_stops_at_top_n() -> None: ...


def test_empty_rankings_give_no_passage() -> None: ...
