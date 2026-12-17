"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_parses_the_submit_queries_tool_call() -> None: ...


async def test_tool_enums_list_the_topics_and_faq_ids_of_the_snapshot() -> None: ...


async def test_same_snapshot_reuses_the_same_tool_definition() -> None: ...


async def test_system_prompt_is_sent_with_cache_control() -> None: ...


async def test_refusal_raises_translation_model_error() -> None: ...


async def test_max_tokens_stop_raises_translation_model_error() -> None: ...


async def test_a_response_without_the_tool_call_raises_translation_model_error() -> None: ...


async def test_input_that_does_not_match_the_schema_raises_translation_model_error() -> None: ...
