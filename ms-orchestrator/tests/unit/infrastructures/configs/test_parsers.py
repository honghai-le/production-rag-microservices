"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_parses_the_bundled_policy_and_scope() -> None: ...


def test_label_mapped_to_stopped_is_invalid() -> None: ...


def test_exclusive_signal_that_is_not_a_handoff_signal_is_invalid() -> None: ...


def test_unknown_action_signal_or_priority_is_invalid() -> None: ...


def test_label_actions_must_cover_every_label_exactly() -> None: ...


def test_parses_the_bundled_faq_with_uuid_ids() -> None: ...


def test_duplicate_or_invalid_faq_id_is_invalid() -> None: ...


def test_parses_appconfig_feature_flag_data_and_hashes_the_text_as_version() -> None: ...


def test_missing_or_non_boolean_flag_is_left_unset() -> None: ...


def test_feature_flags_that_are_not_a_json_mapping_are_invalid() -> None: ...
