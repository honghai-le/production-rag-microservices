"""Behaviour to cover. Template: the tests are named, not written yet.

Start the server in-process on a free port with fake config sources and a fake reasoner, and call
it through a real channel.
"""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_route_maps_actions_tiers_plans_and_signals_to_the_proto_enums() -> None: ...


async def test_optional_fields_are_unset_when_empty() -> None: ...


async def test_too_many_queries_returns_invalid_argument() -> None: ...


async def test_no_policy_returns_unavailable_with_the_error_code_metadata() -> None: ...


async def test_health_check_reports_serving() -> None: ...
