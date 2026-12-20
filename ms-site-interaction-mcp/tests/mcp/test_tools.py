"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_optional_tools_are_hidden_unless_their_tag_is_enabled() -> None: ...


def test_read_only_tools_carry_the_read_only_hint() -> None: ...


def test_page_text_is_wrapped_as_website_content_and_cannot_close_the_wrapper() -> None: ...


def test_application_errors_become_tool_errors_with_their_message() -> None: ...


def test_unexpected_errors_are_masked() -> None: ...


def test_a_sensitive_click_returns_input_required_on_the_2026_07_28_protocol() -> None: ...


def test_a_sensitive_click_is_refused_on_older_protocols() -> None: ...


def test_a_declined_approval_does_not_run_the_step() -> None: ...


def test_the_caller_comes_from_the_token_never_from_arguments() -> None: ...
