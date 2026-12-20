"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_runs_the_lookup_as_the_turns_user() -> None: ...


async def test_queries_are_trimmed_deduplicated_and_capped() -> None: ...


async def test_no_usable_query_raises_invalid_input() -> None: ...


async def test_no_lookups_left_raises_invalid_input() -> None: ...
