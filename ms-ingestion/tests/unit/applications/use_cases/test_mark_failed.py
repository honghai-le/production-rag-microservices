"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_content_rejected_marks_the_version_rejected() -> None: ...


def test_other_errors_mark_the_version_failed() -> None: ...
