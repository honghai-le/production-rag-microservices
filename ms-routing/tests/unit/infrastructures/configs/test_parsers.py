"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_parses_the_bundled_policy_and_scope() -> None: ...


def test_label_mapped_to_stopped_is_invalid() -> None: ...


def test_exclusive_signal_that_is_not_a_handoff_signal_is_invalid() -> None: ...


def test_unknown_action_signal_or_priority_is_invalid() -> None: ...
