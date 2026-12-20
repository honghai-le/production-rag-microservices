"""rag-orchestrator: gRPC on Service Connect as orchestrator:50051.

ms-chatbot calls it instead of ms-query-translator and ms-routing when the context value
planner_mode is orchestrator. It reads the same AppConfig profiles as ms-routing, and the feature flag
orchestrator_agent_planner, which picks the planner strategy on every turn (PLANNER_STRATEGY applies
when the flag can't be read). With the agent strategy it calls ms-retriever (retriever:50051) to check
coverage; rag-retriever opens its port to this stack's security group.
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
                # The flag picks the strategy per turn; PLANNER_STRATEGY is the fallback when it can't be read.
                "FEATURE_FLAGS_SOURCE": "appconfig",
                "FEATURE_FLAGS_PROFILE": "feature-flags",
                "PLANNER_STRATEGY": "agent",
                "PLANNER_THINKING_DISPLAY": "summarized",
                # Single strategy (one Haiku call): the flag switched off, and the baseline on the golden set.
                "PLANNER_MODEL_ID": "anthropic.claude-haiku-5-5",
                "PLANNER_EFFORT": "medium",
                "PLANNER_TIMEOUT_SECONDS": "10",
                # Agent strategy: Sonnet in a loop of at most 3 calls, Opus retries a refused call.
                "AGENT_MODEL_ID": "anthropic.claude-sonnet-5-5",
                "AGENT_FALLBACK_MODEL_ID": "anthropic.claude-opus-5-5",
                "AGENT_EFFORT": "medium",
                "AGENT_MAX_MODEL_CALLS": "3",
                "AGENT_CALL_TIMEOUT_SECONDS": "15",
                "AGENT_DEADLINE_SECONDS": "25",
                "RETRIEVER_TARGET": "retriever:50051",
                "PROBE_TIMEOUT_SECONDS": "3",
                "PROBE_MAX_CALLS": "4",
                "HISTORY_TURNS": "6",
            },
            # The loop has 25 s; the chatbot waits 30 s before it hands off.
            request_timeout=Duration.seconds(33),
        )
        # rag-retriever lets this group reach its gRPC port (the knowledge lookups).
        self.security_group = service.security_group
        service.task_role.add_to_principal_policy(claude_on_bedrock())  # Sonnet, Opus and Haiku
        service.task_role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
                resources=platform.appconfig_read_arns(),
            )
        )
