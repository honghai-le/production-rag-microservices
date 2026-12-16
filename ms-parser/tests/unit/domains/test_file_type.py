"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_detects_kind_from_signature_and_extension() -> None: ...


def test_a_renamed_pdf_is_still_parsed_as_pdf() -> None: ...


def test_an_unknown_file_returns_none() -> None: ...
