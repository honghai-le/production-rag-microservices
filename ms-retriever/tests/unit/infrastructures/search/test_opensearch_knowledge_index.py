"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_access_filter_has_tenant_groups_status_and_validity() -> None: ...


async def test_vector_search_filters_inside_the_knn_query() -> None: ...


async def test_index_version_is_cached_for_the_configured_time() -> None: ...


async def test_search_failure_raises_dependency_unavailable() -> None: ...
