"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_question_ids_are_numbered_q1_q2_in_the_translators_order() -> None: ...


async def test_labels_and_hints_map_to_lowercase_text() -> None: ...


async def test_faq_fields_map_to_none_when_unset() -> None: ...


async def test_an_empty_response_raises_dependency_unavailable() -> None: ...
