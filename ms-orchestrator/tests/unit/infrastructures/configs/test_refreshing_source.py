"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_first_load_failure_is_raised() -> None: ...


async def test_later_failure_keeps_the_last_good_version() -> None: ...


async def test_concurrent_calls_reload_once() -> None: ...


async def test_failed_first_load_waits_refresh_seconds_before_the_next_try() -> None: ...
