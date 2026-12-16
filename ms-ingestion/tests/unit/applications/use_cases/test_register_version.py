"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_the_same_content_for_the_same_tenant_is_not_ingested_twice() -> None: ...


def test_a_retried_step_does_not_create_a_second_record() -> None: ...
