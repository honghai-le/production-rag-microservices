"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_rejects_files_over_max_file_mb() -> None: ...


def test_rejects_files_without_a_parser() -> None: ...


def test_blocks_of_ocr_pages_are_dropped() -> None: ...


def test_unexpected_errors_become_parse_failed() -> None: ...
