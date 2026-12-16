"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_replay_of_another_users_interaction_raises_not_found() -> None: ...


async def test_cancel_of_another_users_interaction_raises_not_found() -> None: ...


async def test_feedback_is_stored_and_forwarded_to_the_validator() -> None: ...
