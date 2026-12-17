"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_a_new_conversation_starts_from_the_default_state() -> None: ...


async def test_saved_state_reads_back_unchanged() -> None: ...


async def test_checkpoints_are_stored_by_stage() -> None: ...
