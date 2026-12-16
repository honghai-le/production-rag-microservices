"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_text_is_never_split_across_sections() -> None: ...


def test_text_is_never_cut_inside_a_sentence() -> None: ...


def test_consecutive_text_chunks_overlap() -> None: ...


def test_a_last_piece_under_min_tokens_is_merged() -> None: ...
