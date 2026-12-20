"""rag-retriever: two Fargate services from one image.

- gRPC on Service Connect as retriever:50051, for ms-chatbot.
- MCP (streamable HTTP) behind an HTTPS ALB, for other agents; OAuth bearer tokens are checked in
  the app (src/presenters/mcp).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

from rag_infra.assets import service_image
from rag_infra.components import GRPC_PORT, FargateApp, GrpcService, foundation_model
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

MCP_PORT = 8080
RERANK_MODEL_ID = "cohere.rerank-v3-5:0"


class RetrieverStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        platform: PlatformStack,
        embedder: lambda_.IFunction,
        config: DeployConfig,
        callers: Mapping[str, ec2.ISecurityGroup] | None = None,
        **kwargs: Any,
    ) -> None:
        """callers: services besides ms-chatbot that call the gRPC port, by name (ms-orchestrator's lookups)."""
        super().__init__(scope, construct_id, **kwargs)
        environment = {
            "EMBEDDER_FUNCTION_NAME": embedder.function_name,
            "OPENSEARCH_HOST": config.opensearch_host,
            "OPENSEARCH_INDEX_ALIAS": "knowledge-live",
            "RERANK_MODEL_ID": RERANK_MODEL_ID,
            "FAQ_SOURCE": "file",
        }
        grpc = GrpcService(
            self,
            "Grpc",
            platform=platform,
            config=config,
            service="ms-retriever",
            discovery_name="retriever",
            cpu=512,
            memory_mib=1024,
            environment=environment,
        )
        for name, security_group in (callers or {}).items():
            grpc.security_group.add_ingress_rule(security_group, ec2.Port.tcp(GRPC_PORT), f"gRPC from {name}")
        mcp = self._mcp(platform, config, environment)
        for role in (grpc.task_role, mcp.task_role):
            embedder.grant_invoke(role)
            role.add_to_principal_policy(foundation_model(self, RERANK_MODEL_ID, "bedrock:InvokeModel"))
            # Read only: search on the live alias and the index version lookup.
            role.add_to_principal_policy(
                iam.PolicyStatement(
                    actions=["es:ESHttpGet", "es:ESHttpPost", "es:ESHttpHead"],
                    resources=[f"{config.opensearch_domain_arn}/*"],
                )
            )
        # TODO: allow both security groups on the OpenSearch domain's security group (it lives outside this app).

    def _mcp(self, platform: PlatformStack, config: DeployConfig, environment: dict[str, str]) -> FargateApp:
        security_group = ec2.SecurityGroup(self, "McpTasks", vpc=platform.vpc, description="ms-retriever MCP tasks")
        mcp = FargateApp(
            self,
            "Mcp",
            platform=platform,
            config=config,
            name="ms-retriever-mcp",
            image=service_image("ms-retriever"),  # same asset as the gRPC service: built once
            command=[
                "uvicorn", "src.presenters.mcp.app:create_app", "--factory",
                "--host", "0.0.0.0", "--port", str(MCP_PORT),
            ],
            cpu=512,
            memory_mib=1024,
            environment={
                **environment,
                "MCP_PORT": str(MCP_PORT),
                "MCP_RESOURCE_URL": f"https://{config.mcp_domain}/mcp",
                "MCP_ISSUER_URL": config.mcp_issuer_url,
                "MCP_JWKS_URL": config.mcp_jwks_url,
                "MCP_AUDIENCE": config.mcp_audience,
                "MCP_ALLOWED_HOSTS": json.dumps([config.mcp_domain]),
                "MCP_ALLOWED_ORIGINS": "[]",
            },
            port=MCP_PORT,
            port_name="http",
            app_protocol=ecs.AppProtocol.http,
            security_group=security_group,
            health_check=ecs.HealthCheck(
                command=["CMD", "python", "-m", "src.presenters.mcp.healthcheck"],
                interval=Duration.seconds(30),
                timeout=Duration.seconds(5),
                retries=3,
                start_period=Duration.seconds(30),
            ),
        )
        alb = elbv2.ApplicationLoadBalancer(
            self,
            "McpLoadBalancer",
            vpc=platform.vpc,
            # Internal unless the agents that use it are outside the VPC (context mcp_internet_facing).
            internet_facing=config.mcp_internet_facing,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PUBLIC if config.mcp_internet_facing else ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            idle_timeout=Duration.seconds(300),  # streamable HTTP keeps a response open for SSE
        )
        listener = alb.add_listener(
            "Https",
            port=443,
            protocol=elbv2.ApplicationProtocol.HTTPS,
            certificates=[elbv2.ListenerCertificate.from_arn(config.certificate_arn)],
            ssl_policy=elbv2.SslPolicy.RECOMMENDED_TLS,
            open=config.mcp_internet_facing,
        )
        # TODO: when internal, open 443 to the security groups or CIDRs of the agents that call it.
        listener.add_targets(
            "McpTargets",
            port=MCP_PORT,
            protocol=elbv2.ApplicationProtocol.HTTP,
            targets=[mcp.service.load_balancer_target(container_name="app", container_port=MCP_PORT)],
            deregistration_delay=Duration.seconds(30),
            health_check=elbv2.HealthCheck(path="/health", healthy_http_codes="200"),
        )
        CfnOutput(self, "McpLoadBalancerDns", value=alb.load_balancer_dns_name)
        return mcp
