"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_citation_to_an_unknown_passage_fails() -> None: ...


def test_a_number_missing_from_the_cited_passage_fails() -> None: ...


def test_the_same_number_written_differently_passes() -> None: ...


def test_a_sentence_without_figures_or_citations_passes() -> None: ...
