"""rag-orchestrator: gRPC on Service Connect as orchestrator:50051.

ms-chatbot calls it instead of ms-query-translator and ms-routing when the context value
planner_mode is orchestrator. It reads the same AppConfig profiles as ms-routing.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

from rag_infra.components import GrpcService, claude_on_bedrock
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class OrchestratorStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        service = GrpcService(
            self,
            "Service",
            platform=platform,
            config=config,
            service="ms-orchestrator",
            discovery_name="orchestrator",
            cpu=512,
            memory_mib=1024,
            environment={
                "POLICY_SOURCE": "appconfig",
                "SCOPE_SOURCE": "appconfig",
                "APPCONFIG_APPLICATION": platform.appconfig_application_name,
                "APPCONFIG_ENVIRONMENT": platform.appconfig_environment_name,
                "POLICY_PROFILE": "routing-policy",
                "SCOPE_PROFILE": "assistant-scope",
                # The FAQ is in the image for now (config/faq.yaml), as for ms-query-translator.
                "FAQ_SOURCE": "file",
                "CONFIG_REFRESH_SECONDS": "60",
                "PLANNER_MODEL_ID": "anthropic.claude-haiku-5-5",
                "PLANNER_EFFORT": "medium",
                "PLANNER_THINKING_DISPLAY": "summarized",
                "PLANNER_TIMEOUT_SECONDS": "10",
                "HISTORY_TURNS": "6",
            },
            # The model has 10 s; the chatbot waits 15 s before it hands off.
            request_timeout=Duration.seconds(18),
        )
        service.task_role.add_to_principal_policy(claude_on_bedrock())
        service.task_role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
                resources=platform.appconfig_read_arns(),
            )
        )
