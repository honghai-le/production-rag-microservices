"""Behaviour to cover. Template: the tests are named, not written yet.

Start the server in-process on a free port with a fake policy source, and call it through a real channel.
"""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


async def test_route_maps_scenarios_to_the_proto_enum() -> None: ...


async def test_too_many_queries_returns_invalid_argument() -> None: ...


async def test_no_policy_returns_unavailable_with_the_error_code_metadata() -> None: ...


async def test_health_check_reports_serving() -> None: ...
