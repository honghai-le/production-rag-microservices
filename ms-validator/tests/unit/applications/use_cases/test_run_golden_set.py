"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_a_metric_below_its_gate_fails_the_run() -> None: ...


async def test_a_regression_larger_than_max_regression_fails_the_run() -> None: ...


async def test_cases_are_asked_a_few_at_a_time() -> None: ...
