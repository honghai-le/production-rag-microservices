"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_chunks_use_search_document() -> None: ...


def test_cached_chunks_are_not_sent_to_the_model() -> None: ...


def test_output_has_one_line_per_chunk_in_input_order() -> None: ...
