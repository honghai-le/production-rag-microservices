"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_every_query_gets_a_keyword_and_a_vector_search_with_the_access_filter_user() -> None: ...


async def test_each_query_is_reranked_against_itself() -> None: ...


async def test_sufficient_only_when_every_query_is_covered() -> None: ...


async def test_passages_below_the_floor_are_dropped() -> None: ...


async def test_duplicate_and_blank_queries_are_removed() -> None: ...


async def test_rejects_no_query_and_too_many_queries() -> None: ...


async def test_top_n_is_capped() -> None: ...
