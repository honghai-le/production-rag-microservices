"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_parses_the_bundled_scope_and_faq_files() -> None: ...


def test_scope_without_covered_topics_is_invalid() -> None: ...


def test_duplicate_topic_ids_are_invalid() -> None: ...


def test_other_cannot_be_a_topic_id() -> None: ...


def test_faq_id_must_be_a_uuid() -> None: ...


def test_duplicate_faq_ids_are_invalid() -> None: ...


def test_faq_valid_until_must_be_a_date() -> None: ...
