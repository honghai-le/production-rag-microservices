"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_queries_are_sent_with_question_ids_state_and_history() -> None: ...


async def test_actions_plans_and_handoffs_map_from_the_proto_enums() -> None: ...


async def test_an_unspecified_action_raises_dependency_unavailable() -> None: ...


async def test_optional_fields_map_to_none_when_unset() -> None: ...
