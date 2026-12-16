"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_unmask_restores_only_allowed_entity_types() -> None: ...


async def test_unknown_or_expired_tokens_are_left_as_they_are() -> None: ...
