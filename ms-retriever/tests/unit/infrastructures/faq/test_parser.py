"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_parses_the_bundled_faq_with_answers_and_audiences() -> None: ...


def test_invalid_uuid_date_or_missing_answer_is_invalid() -> None: ...


def test_duplicate_ids_are_invalid() -> None: ...
