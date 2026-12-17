"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_render_fills_every_placeholder_by_name() -> None: ...


def test_render_fails_on_a_placeholder_without_a_value() -> None: ...


def test_render_fails_on_a_value_without_a_placeholder() -> None: ...


def test_braces_in_faq_text_are_kept_as_text() -> None: ...


def test_faq_block_lists_questions_and_alternates_but_no_answers() -> None: ...


def test_faq_short_ids_follow_file_order_and_skip_expired_entries() -> None: ...


def test_scope_block_lists_covered_and_refused_topics() -> None: ...
