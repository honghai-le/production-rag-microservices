"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_rules_settle_unflagged_queries_without_calling_the_reasoner() -> None: ...


async def test_flagged_queries_go_to_the_reasoner_in_one_call() -> None: ...


async def test_reasoner_failure_keeps_the_rules_decisions_marked_degraded() -> None: ...


async def test_a_query_missing_from_the_reasoner_answer_is_degraded() -> None: ...


async def test_proposals_for_unknown_question_ids_are_ignored() -> None: ...


async def test_parts_come_back_in_the_request_order() -> None: ...


async def test_audit_runs_in_the_background_and_never_changes_the_answer() -> None: ...


async def test_reasoning_summary_is_logged_and_not_returned() -> None: ...


async def test_no_policy_or_scope_raises_config_unavailable() -> None: ...


async def test_rejects_zero_or_too_many_queries_and_duplicate_ids() -> None: ...
