"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_emergency_stop_by_topic_label_or_phrase_wins_over_every_other_rule() -> None: ...


def test_needs_human_label_is_a_final_handoff() -> None: ...


def test_hard_handoff_phrase_wins_over_an_faq_match() -> None: ...


def test_final_decisions_are_never_escalated() -> None: ...


def test_refused_topic_is_refused() -> None: ...


def test_faq_match_on_a_knowledge_question_answers_from_the_faq() -> None: ...


def test_faq_id_on_another_label_is_ignored() -> None: ...


def test_each_label_maps_to_its_action() -> None: ...


def test_search_gets_a_single_lookup_with_the_query() -> None: ...


def test_unknown_label_goes_to_clarify() -> None: ...


def test_clarify_at_the_limit_becomes_a_handoff() -> None: ...


def test_needs_reasoning_hints_review_keywords_and_state_escalate() -> None: ...


def test_knowledge_question_with_topic_other_escalates() -> None: ...


def test_phrases_match_whole_words_only() -> None: ...
