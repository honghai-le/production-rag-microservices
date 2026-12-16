"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_check_input_returns_the_masked_text_when_allowed() -> None: ...


async def test_a_bedrock_error_returns_unavailable_never_allowed() -> None: ...


async def test_text_over_the_limit_returns_invalid_argument() -> None: ...
