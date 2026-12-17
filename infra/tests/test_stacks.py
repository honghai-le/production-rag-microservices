"""Stack tests with aws_cdk.assertions. Synth them with bundling off: -c aws:cdk:bundling-stacks=[]."""

import pytest

pytestmark = pytest.mark.skip(reason="template: not implemented yet")


def test_app_synthesizes_every_stack_without_warnings() -> None: ...


def test_each_grpc_service_publishes_its_service_connect_name_on_port_50051() -> None: ...


def test_only_the_chatbot_security_group_reaches_the_grpc_ports() -> None: ...


def test_chatbot_is_a_service_connect_client_only() -> None: ...


def test_guardrail_scan_listener_forwards_only_scan_content() -> None: ...


def test_state_machine_role_can_invoke_every_step_function() -> None: ...


def test_retriever_grpc_and_mcp_tasks_share_one_image() -> None: ...


def test_missing_context_values_are_reported() -> None: ...
