"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_health_answers_without_a_token() -> None: ...


def test_auth_mode_none_is_refused_outside_local_runs() -> None: ...


def test_agentcore_backend_needs_a_shared_session_store() -> None: ...
