"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_any_rpc_error_raises_guardrail_unavailable() -> None: ...


async def test_a_missed_deadline_fails_closed() -> None: ...


async def test_the_request_id_is_sent_as_metadata() -> None: ...
