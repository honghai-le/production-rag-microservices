"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_keyword_and_vector_searches_run_for_every_query() -> None: ...


async def test_best_rerank_score_below_the_minimum_is_not_sufficient() -> None: ...


async def test_no_hits_is_not_sufficient() -> None: ...
