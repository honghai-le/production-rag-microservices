"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_reads_only_the_requested_pages() -> None: ...


def test_falls_back_to_textract_when_claude_fails() -> None: ...


def test_raises_vision_model_error_when_claude_fails_and_the_fallback_is_off() -> None: ...


def test_rejects_files_that_are_not_images_or_pdfs() -> None: ...


def test_unexpected_errors_become_ocr_failed() -> None: ...


def test_method_is_mixed_when_pages_were_read_both_ways() -> None: ...
