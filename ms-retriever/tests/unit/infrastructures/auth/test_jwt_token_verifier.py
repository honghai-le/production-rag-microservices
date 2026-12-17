"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_valid_token_returns_claims_scopes_and_client_id() -> None: ...


async def test_wrong_issuer_audience_or_expired_token_returns_none() -> None: ...


async def test_token_without_tenant_returns_none() -> None: ...
