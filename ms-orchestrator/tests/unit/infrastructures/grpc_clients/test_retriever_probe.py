"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_sends_the_user_context_queries_top_n_and_request_id() -> None: ...


async def test_maps_each_coverage_entry_to_a_probe_in_order() -> None: ...


async def test_titles_come_from_the_passages_that_matched_the_query_deduplicated() -> None: ...


async def test_sufficient_is_enough_matched_is_partial_otherwise_none() -> None: ...


async def test_passage_text_is_never_returned() -> None: ...


async def test_rpc_errors_raise_dependency_unavailable() -> None: ...
