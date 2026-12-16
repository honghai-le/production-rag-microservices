"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_register_version_returns_the_whole_state_for_the_next_steps() -> None: ...


def test_a_bad_event_raises_invalid_input_error() -> None: ...


def test_error_class_names_match_the_state_machine_retry_lists() -> None: ...
