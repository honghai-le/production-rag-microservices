"""rag-query-translator: gRPC on Service Connect as query-translator:50051."""

from __future__ import annotations

from typing import Any

from aws_cdk import Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

from rag_infra.components import GrpcService, claude_on_bedrock
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class QueryTranslatorStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        service = GrpcService(
            self,
            "Service",
            platform=platform,
            config=config,
            service="ms-query-translator",
            discovery_name="query-translator",
            cpu=512,
            memory_mib=1024,
            environment={
                "TRANSLATOR_MODEL_ID": "anthropic.claude-haiku-5-5",
                "TRANSLATOR_EFFORT": "low",
                "MAX_QUERIES": "3",
                "HISTORY_TURNS": "6",
                "SCOPE_SOURCE": "appconfig",
                "APPCONFIG_APPLICATION": platform.appconfig_application_name,
                "APPCONFIG_ENVIRONMENT": platform.appconfig_environment_name,
                "SCOPE_PROFILE": "assistant-scope",
                # The FAQ is in the image for now (config/faq.yaml); a database source comes later.
                "FAQ_SOURCE": "file",
            },
        )
        service.task_role.add_to_principal_policy(claude_on_bedrock())
        service.task_role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
                resources=platform.appconfig_read_arns(),
            )
        )
