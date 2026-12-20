"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_questions_keep_the_orchestrators_question_ids_and_order() -> None: ...


async def test_an_unspecified_label_is_kept_as_text() -> None: ...


async def test_decisions_and_handoffs_parse_like_routing_responses() -> None: ...


async def test_no_parts_or_an_unknown_action_raises_dependency_unavailable() -> None: ...


async def test_a_grpc_error_raises_dependency_unavailable() -> None: ...
