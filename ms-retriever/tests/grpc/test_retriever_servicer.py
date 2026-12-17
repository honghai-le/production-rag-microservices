"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_retrieve_maps_passages_coverage_and_index_version() -> None: ...


async def test_unset_top_n_uses_the_service_default() -> None: ...


async def test_faq_not_found_returns_not_found_with_the_error_code_metadata() -> None: ...


async def test_health_check_reports_serving() -> None: ...
