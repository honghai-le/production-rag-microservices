"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_returns_one_decision_per_query_with_the_policy_version() -> None: ...


async def test_rejects_an_empty_list_or_more_than_ten_queries() -> None: ...


async def test_no_policy_at_all_fails_closed() -> None: ...
