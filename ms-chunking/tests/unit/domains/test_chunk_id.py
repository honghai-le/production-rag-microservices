"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_the_same_document_gives_the_same_chunk_ids() -> None: ...


def test_unchanged_text_keeps_its_id_in_a_new_document_version() -> None: ...
