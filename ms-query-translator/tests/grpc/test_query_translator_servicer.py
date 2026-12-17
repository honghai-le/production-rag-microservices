"""Behaviour to cover. Template: the tests are named, not written yet."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_translate_maps_labels_and_reasoning_hints_to_the_proto_enums() -> None: ...


async def test_faq_id_is_unset_when_no_entry_matched() -> None: ...


async def test_returns_scope_and_faq_versions() -> None: ...


async def test_blank_message_returns_invalid_argument() -> None: ...


async def test_no_scope_returns_unavailable() -> None: ...
