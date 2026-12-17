"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_splits_a_compound_message_into_labeled_queries() -> None: ...


async def test_caps_the_number_of_queries() -> None: ...


async def test_drops_empty_and_duplicate_queries() -> None: ...


async def test_sends_only_the_last_history_turns() -> None: ...


async def test_maps_the_faq_short_id_to_the_entry_uuid() -> None: ...


async def test_drops_an_unknown_faq_id() -> None: ...


async def test_drops_an_faq_id_on_a_query_that_is_not_a_knowledge_question() -> None: ...


async def test_leaves_expired_faq_entries_out_of_the_prompt() -> None: ...


async def test_unknown_topic_becomes_other() -> None: ...


async def test_any_reasoning_hint_sets_needs_reasoning() -> None: ...


async def test_returns_the_scope_and_faq_versions() -> None: ...


async def test_model_error_falls_back_to_one_unclear_query_that_needs_reasoning() -> None: ...


async def test_no_scope_raises_config_unavailable() -> None: ...


async def test_no_faq_still_translates_without_faq_ids() -> None: ...


async def test_rejects_a_blank_message() -> None: ...
