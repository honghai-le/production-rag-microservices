"""rag-chatbot: the REST + SSE edge, behind the public HTTPS load balancer of rag-platform.

It is a Service Connect client only: it reaches guardrail, query-translator, routing (or orchestrator),
retriever and validator by name, and nothing inside the cluster calls it.
"""

from __future__ import annotations

import json
from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from constructs import Construct

from rag_infra.assets import service_image
from rag_infra.components import FargateApp, claude_on_bedrock, secrets_under
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

HTTP_PORT = 8000


class ChatbotStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        chatbot = FargateApp(
            self,
            "Service",
            platform=platform,
            config=config,
            name="ms-chatbot",
            image=service_image("ms-chatbot"),
            cpu=1024,
            memory_mib=2048,
            environment={
                "API_PREFIX": "/api/v1",
                "CORS_ALLOWED_ORIGINS": json.dumps([config.web_app_origin]),
                "PLANNER_MODE": config.planner_mode,  # context planner_mode: split or orchestrator
                "GUARDRAIL_TARGET": "guardrail:50051",
                "QUERY_TRANSLATOR_TARGET": "query-translator:50051",
                "ROUTING_TARGET": "routing:50051",
                "ORCHESTRATOR_TARGET": "orchestrator:50051",
                "RETRIEVER_TARGET": "retriever:50051",
                "VALIDATOR_TARGET": "validator:50051",
                "ROUTING_TIMEOUT_SECONDS": "12",
                "ORCHESTRATOR_TIMEOUT_SECONDS": "15",
                "RETRIEVE_TIMEOUT_SECONDS": "10",
                "CASE_EVENT_BUS": platform.case_bus.event_bus_name,
                "DEFAULT_HANDOFF_QUEUE": "general",
                "ANSWER_MODEL_ID": "anthropic.claude-opus-5-5",
                "ANSWER_EFFORT": "medium",
                "MONGO_URI_SECRET_ID": f"rag/{config.stage}/chatbot/docdb",
                "JWT_ISSUER": config.jwt_issuer,
                "JWT_AUDIENCE": config.jwt_audience,
                "JWT_JWKS_URL": config.jwt_jwks_url,
            },
            port=HTTP_PORT,
            port_name="http",
            app_protocol=ecs.AppProtocol.http,
            security_group=platform.chatbot_security_group,
            service_connect=ecs.ServiceConnectProps(),  # client only
            # Let an open answer stream finish before the task stops (the ALB drains for as long).
            stop_timeout=Duration.seconds(120),
            health_check=ecs.HealthCheck(
                command=[
                    "CMD", "python", "-c",
                    f"import urllib.request; urllib.request.urlopen('http://127.0.0.1:{HTTP_PORT}/health', timeout=2)",
                ],
                interval=Duration.seconds(30),
                timeout=Duration.seconds(5),
                retries=3,
                start_period=Duration.seconds(20),
            ),
            max_count=10,
        )
        chatbot.task_role.add_to_principal_policy(claude_on_bedrock())
        chatbot.task_role.add_to_principal_policy(secrets_under(self, f"rag/{config.stage}/chatbot/"))
        platform.case_bus.grant_put_events_to(chatbot.task_role)

        # The public load balancer is in rag-platform (see there why); this stack adds its route.
        target_group = elbv2.ApplicationTargetGroup(
            self,
            "Targets",
            vpc=platform.vpc,
            port=HTTP_PORT,
            protocol=elbv2.ApplicationProtocol.HTTP,
            target_type=elbv2.TargetType.IP,
            deregistration_delay=Duration.seconds(120),
            health_check=elbv2.HealthCheck(path="/health", healthy_http_codes="200"),
            targets=[chatbot.service.load_balancer_target(container_name="app", container_port=HTTP_PORT)],
        )
        elbv2.ApplicationListenerRule(
            self,
            "Route",
            listener=platform.public_listener,
            priority=10,
            conditions=[elbv2.ListenerCondition.path_patterns(["/api/v1/*", "/health"])],
            action=elbv2.ListenerAction.forward([target_group]),
        )
