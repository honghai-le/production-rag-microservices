"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_question_is_saved_before_any_other_call() -> None: ...


async def test_blocked_input_answers_with_a_refusal_and_calls_nothing_else() -> None: ...


async def test_guardrail_failure_ends_with_an_error_event_fail_closed() -> None: ...


async def test_non_rag_scenarios_answer_in_one_event() -> None: ...


async def test_weak_evidence_asks_a_clarifying_question() -> None: ...


async def test_a_sentence_that_fails_the_output_check_is_never_sent() -> None: ...


async def test_failed_support_check_retracts_the_answer() -> None: ...


async def test_model_refusal_retracts_with_a_refusal_text() -> None: ...


async def test_every_path_ends_with_done() -> None: ...


async def test_every_event_is_logged_with_a_sequence_number() -> None: ...


async def test_only_verified_answers_are_cached() -> None: ...
