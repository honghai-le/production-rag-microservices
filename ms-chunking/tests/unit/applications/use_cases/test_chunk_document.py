"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_each_figure_is_one_chunk_with_its_image_uri() -> None: ...


def test_every_chunk_has_access_and_citation_metadata() -> None: ...


def test_a_document_without_tenant_raises_invalid_document() -> None: ...
