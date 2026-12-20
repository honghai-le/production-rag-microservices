"""A gRPC server on port 50051, published on ECS Service Connect as <discovery_name>:50051.

ms-chatbot's security group may connect; a stack adds other callers on .security_group (rag-retriever
lets ms-orchestrator in). The Service Connect proxy speaks HTTP/2 and balances per request, so long-lived
channels still spread over every task.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from aws_cdk import Duration
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from constructs import Construct

from rag_infra.assets import service_image
from rag_infra.components.fargate_app import FargateApp
from rag_infra.config import DeployConfig

if TYPE_CHECKING:
    from rag_infra.stacks.platform import PlatformStack

GRPC_PORT = 50051
# The image's gRPC health client (src/presenters/grpc/healthcheck.py). ECS ignores the Dockerfile's HEALTHCHECK.
GRPC_HEALTH_CHECK = ecs.HealthCheck(
    command=["CMD", "python", "-m", "src.presenters.grpc.healthcheck"],
    interval=Duration.seconds(30),
    timeout=Duration.seconds(5),
    retries=3,
    start_period=Duration.seconds(30),
)


class GrpcService(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        platform: PlatformStack,
        config: DeployConfig,
        service: str,
        discovery_name: str,
        cpu: int,
        memory_mib: int,
        environment: Mapping[str, str],
        request_timeout: Duration = Duration.seconds(15),
        desired_count: int = 2,
        max_count: int = 6,
    ) -> None:
        super().__init__(scope, construct_id)
        self.security_group = ec2.SecurityGroup(
            self, "SecurityGroup", vpc=platform.vpc, description=f"{service} tasks", allow_all_outbound=True
        )
        self.security_group.add_ingress_rule(
            platform.chatbot_security_group, ec2.Port.tcp(GRPC_PORT), "gRPC from ms-chatbot"
        )
        self.app = FargateApp(
            self,
            "App",
            platform=platform,
            config=config,
            name=service,
            image=service_image(service),
            cpu=cpu,
            memory_mib=memory_mib,
            environment={"GRPC_PORT": str(GRPC_PORT), **environment},
            port=GRPC_PORT,
            port_name="grpc",
            app_protocol=ecs.AppProtocol.grpc,
            security_group=self.security_group,
            service_connect=ecs.ServiceConnectProps(
                services=[
                    ecs.ServiceConnectService(
                        port_mapping_name="grpc",
                        discovery_name=discovery_name,
                        dns_name=discovery_name,
                        port=GRPC_PORT,
                        # Longer than the slowest call's own deadline, so the client's deadline decides.
                        per_request_timeout=request_timeout,
                    )
                ]
            ),
            health_check=GRPC_HEALTH_CHECK,
            desired_count=desired_count,
            max_count=max_count,
        )
        self.service = self.app.service
        self.task_role = self.app.task_role
