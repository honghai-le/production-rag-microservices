"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_passages_and_coverage_map_from_the_response() -> None: ...


async def test_the_user_context_is_sent_with_every_call() -> None: ...


async def test_faq_not_found_returns_none() -> None: ...


async def test_other_grpc_errors_raise_dependency_unavailable() -> None: ...
