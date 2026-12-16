"""Behaviour to cover. Template: the tests are named, not written yet.

Pattern (as in the service template): create_app(), replace the lifespan's clients, then
app.dependency_overrides[get_current_user] = lambda: user and app.dependency_overrides[get_chat_use_case] = ...
"""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_health_endpoint_returns_service_metadata() -> None: ...


def test_chat_without_a_token_returns_401_with_www_authenticate() -> None: ...


def test_chat_streams_sse_events_with_ids_and_the_interaction_id_header() -> None: ...


def test_chat_with_an_empty_message_returns_422() -> None: ...


def test_replay_of_another_users_interaction_returns_404() -> None: ...


def test_replay_resumes_after_last_event_id() -> None: ...
