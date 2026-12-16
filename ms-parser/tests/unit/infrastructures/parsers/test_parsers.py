"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_docx_headings_become_heading_blocks_with_levels() -> None: ...


def test_each_sheet_becomes_one_page_and_one_table() -> None: ...


def test_csv_encoding_is_detected() -> None: ...


def test_password_protected_pdf_raises_corrupt_file_error() -> None: ...
