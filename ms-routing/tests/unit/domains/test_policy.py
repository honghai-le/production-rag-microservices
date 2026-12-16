"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_emergency_stop_wins_over_every_other_rule() -> None: ...


def test_needs_human_label_always_hands_off() -> None: ...


def test_handoff_keyword_hands_off_even_when_the_label_says_rag() -> None: ...


def test_fixed_answer_is_used_only_for_its_audiences_and_until_valid_until() -> None: ...


def test_each_label_maps_to_its_scenario() -> None: ...


def test_unknown_label_goes_to_clarify() -> None: ...
