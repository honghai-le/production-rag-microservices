"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_an_expired_token_raises_authentication_error() -> None: ...


async def test_a_wrong_audience_raises_authentication_error() -> None: ...


async def test_a_token_without_tenant_raises_authentication_error() -> None: ...
