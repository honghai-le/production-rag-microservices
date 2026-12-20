"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_strong_complaint_incident_or_legal_risk_holds_every_answer() -> None: ...


def test_handoffs_of_the_turn_merge_reasons_and_take_the_highest_priority() -> None: ...


def test_hard_phrase_in_the_whole_message_hands_off_even_if_no_part_did() -> None: ...


def test_queue_comes_from_the_topic_of_the_first_handoff() -> None: ...


def test_no_handoff_and_no_hold_when_every_part_answers() -> None: ...
