"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_strong_handoff_signal_overrides_the_proposed_action() -> None: ...


def test_unverified_quote_keeps_its_signal_and_is_marked() -> None: ...


def test_weak_signal_does_not_change_the_action() -> None: ...


def test_strong_missing_detail_turns_search_into_clarify() -> None: ...


def test_answer_faq_without_a_candidate_becomes_search() -> None: ...


def test_unknown_topic_keeps_the_translator_topic() -> None: ...


def test_search_queries_are_deduplicated_capped_and_never_empty() -> None: ...


def test_plan_none_on_a_search_becomes_single_lookup() -> None: ...


def test_degraded_keeps_the_rules_decision_and_marks_it() -> None: ...
