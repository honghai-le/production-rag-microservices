"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_returns_the_answer_and_the_catalog_version() -> None: ...


async def test_unknown_expired_and_other_audience_all_raise_the_same_not_found() -> None: ...


async def test_empty_faq_id_is_invalid_input() -> None: ...
