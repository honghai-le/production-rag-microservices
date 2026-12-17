"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_expired_entry_is_not_visible() -> None: ...


def test_entry_without_audiences_is_visible_to_everyone() -> None: ...


def test_entry_is_visible_only_to_its_audience_roles() -> None: ...
