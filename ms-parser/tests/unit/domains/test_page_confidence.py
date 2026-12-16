"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_scanned_pages_are_listed_for_ocr() -> None: ...


def test_pages_with_broken_font_encoding_are_listed_for_ocr() -> None: ...


def test_a_page_mostly_covered_by_an_image_is_listed_for_ocr() -> None: ...
