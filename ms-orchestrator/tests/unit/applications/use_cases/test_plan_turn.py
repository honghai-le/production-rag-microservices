"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_stop_or_held_handoff_returns_one_part_without_calling_the_model() -> None: ...


async def test_splits_a_complex_message_into_numbered_questions_in_order() -> None: ...


async def test_more_questions_than_max_questions_are_dropped() -> None: ...


async def test_duplicate_and_empty_questions_are_dropped() -> None: ...


async def test_unknown_topic_becomes_other() -> None: ...


async def test_unknown_faq_ref_or_faq_ref_on_another_label_is_dropped() -> None: ...


async def test_faq_ref_maps_to_the_entry_uuid_and_question_never_the_answer() -> None: ...


async def test_planner_failure_hands_the_turn_off_marked_degraded() -> None: ...


async def test_no_usable_question_hands_the_turn_off_marked_degraded() -> None: ...


async def test_turn_decision_holds_answers_on_an_exclusive_handoff() -> None: ...


async def test_reasoning_summary_is_logged_and_not_returned() -> None: ...


async def test_no_policy_or_scope_raises_config_unavailable() -> None: ...


async def test_missing_faq_still_plans_without_faq_ids() -> None: ...


async def test_rejects_an_empty_or_too_long_message() -> None: ...
