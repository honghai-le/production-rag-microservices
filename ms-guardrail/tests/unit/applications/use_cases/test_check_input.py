"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_blocked_input_is_never_masked_or_passed_on() -> None: ...


async def test_allowed_input_comes_back_masked_and_the_values_go_to_the_vault() -> None: ...


async def test_the_same_value_gets_the_same_token_in_one_interaction() -> None: ...


async def test_a_vault_error_raises_masking_error() -> None: ...
