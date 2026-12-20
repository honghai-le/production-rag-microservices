"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_sends_adaptive_thinking_with_the_configured_display_and_tool_choice_auto() -> None: ...


async def test_returns_the_thinking_summary_with_the_questions() -> None: ...


async def test_tool_schema_is_identical_on_every_call() -> None: ...


async def test_empty_faq_ref_and_language_become_none() -> None: ...


async def test_refusal_and_max_tokens_raise_planner_error() -> None: ...


async def test_timeout_raises_planner_error() -> None: ...


async def test_an_item_that_does_not_match_the_schema_is_dropped() -> None: ...
