"""Behaviour to cover. Template: the tests are named, not written yet.

Start the app with its lifespan through httpx.ASGITransport, with fake adapters and a test JWKS.
"""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_request_without_a_token_gets_401_with_the_resource_metadata_url() -> None: ...


async def test_token_without_the_required_scope_is_rejected() -> None: ...


async def test_search_knowledge_uses_the_user_from_the_token_not_the_arguments() -> None: ...


async def test_get_faq_answer_miss_is_a_tool_error_that_says_to_search() -> None: ...


async def test_unknown_host_header_is_rejected() -> None: ...


async def test_health_needs_no_token() -> None: ...
