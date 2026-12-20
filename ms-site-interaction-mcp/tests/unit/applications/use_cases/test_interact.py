"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_buttons_cannot_be_pressed_on_a_read_only_site() -> None: ...


def test_a_purchase_button_needs_confirmation() -> None: ...


def test_an_approval_only_applies_to_the_same_action_on_the_same_element_and_page() -> None: ...


def test_account_change_buttons_are_always_refused() -> None: ...


def test_protected_fields_are_never_typed_into() -> None: ...


def test_enter_in_a_field_is_guarded_like_a_click_on_the_forms_submit_button() -> None: ...


def test_fill_form_checks_every_field_before_changing_any() -> None: ...


def test_an_armed_dialog_answer_is_used_once() -> None: ...
