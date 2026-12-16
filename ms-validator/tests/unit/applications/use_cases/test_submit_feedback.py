"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_thumbs_down_goes_to_the_review_queue() -> None: ...


async def test_thumbs_up_only_records_a_metric() -> None: ...
