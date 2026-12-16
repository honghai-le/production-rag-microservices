"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_a_failed_reload_keeps_the_last_good_policy() -> None: ...


async def test_an_unchanged_appconfig_response_keeps_the_current_policy() -> None: ...


async def test_concurrent_calls_reload_once() -> None: ...
