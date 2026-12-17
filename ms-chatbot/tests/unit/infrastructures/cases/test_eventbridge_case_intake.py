"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_one_handoff_requested_event_is_put_on_the_bus() -> None: ...


async def test_a_failed_entry_raises_dependency_unavailable() -> None: ...
