"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_health_endpoint_returns_service_metadata() -> None: ...


def test_a_request_without_verified_claims_returns_401() -> None: ...


def test_create_upload_without_the_uploader_role_returns_403() -> None: ...


def test_create_upload_takes_the_tenant_from_the_token_not_the_body() -> None: ...


def test_a_filename_with_a_path_returns_422() -> None: ...


def test_a_document_of_another_tenant_returns_404() -> None: ...


def test_approving_a_version_not_in_staging_returns_409() -> None: ...
