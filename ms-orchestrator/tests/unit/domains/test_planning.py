"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_emergency_stop_phrase_stops_the_whole_turn_before_the_model() -> None: ...


def test_hard_handoff_phrase_of_an_exclusive_kind_hands_the_turn_off_before_the_model() -> None: ...


def test_hard_handoff_phrase_of_another_kind_still_lets_the_model_split_the_message() -> None: ...


def test_final_rule_decisions_win_over_the_model() -> None: ...


def test_refused_topic_stays_refused_when_the_model_proposes_search() -> None: ...


def test_model_may_make_a_decision_stricter_than_the_rules() -> None: ...


def test_strong_handoff_signal_with_a_verified_quote_hands_off() -> None: ...


def test_signal_quote_not_in_the_message_is_not_verified() -> None: ...


def test_answer_faq_without_an_accepted_faq_id_becomes_search() -> None: ...


def test_unavailable_hands_off_with_tier_degraded_and_planner_unavailable() -> None: ...
