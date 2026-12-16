"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_approve_makes_the_new_version_live_before_superseding_the_old_one() -> None: ...


def test_reject_deletes_the_staging_chunks() -> None: ...


def test_a_version_of_another_tenant_raises_not_found() -> None: ...
