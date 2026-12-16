"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_splits_a_compound_message_into_labeled_queries() -> None: ...


async def test_caps_the_number_of_queries() -> None: ...


async def test_sends_only_the_last_history_turns() -> None: ...


async def test_model_error_falls_back_to_one_unclear_query() -> None: ...


async def test_rejects_a_blank_message() -> None: ...
