"""rag-routing: gRPC on Service Connect as routing:50051."""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

from rag_infra.components import GrpcService, claude_on_bedrock
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class RoutingStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        service = GrpcService(
            self,
            "Service",
            platform=platform,
            config=config,
            service="ms-routing",
            discovery_name="routing",
            cpu=256,
            memory_mib=512,
            environment={
                "POLICY_SOURCE": "appconfig",
                "SCOPE_SOURCE": "appconfig",
                "APPCONFIG_APPLICATION": platform.appconfig_application_name,
                "APPCONFIG_ENVIRONMENT": platform.appconfig_environment_name,
                "POLICY_PROFILE": "routing-policy",
                "SCOPE_PROFILE": "assistant-scope",
                "CONFIG_REFRESH_SECONDS": "60",
                "ROUTER_MODEL_ID": "anthropic.claude-haiku-5-5",
                "ROUTER_EFFORT": "medium",
                "ROUTER_THINKING_DISPLAY": "summarized",
                "ROUTER_TIMEOUT_SECONDS": "8",
                "HISTORY_TURNS": "6",
                "AUDIT_SAMPLE_RATE": "0.2",
            },
            # The model tier has 8 s; the chatbot waits 12 s before it hands off.
            request_timeout=Duration.seconds(15),
        )
        service.task_role.add_to_principal_policy(claude_on_bedrock())
        service.task_role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
                resources=platform.appconfig_read_arns(),
            )
        )
