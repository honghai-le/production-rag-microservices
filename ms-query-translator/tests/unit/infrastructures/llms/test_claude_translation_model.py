"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_parses_the_submit_queries_tool_call() -> None: ...


async def test_refusal_raises_translation_model_error() -> None: ...


async def test_a_response_without_the_tool_call_raises_translation_model_error() -> None: ...
