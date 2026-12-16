"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_check_answer_maps_verdicts_to_the_proto_enum() -> None: ...


async def test_unspecified_rating_returns_invalid_argument() -> None: ...
