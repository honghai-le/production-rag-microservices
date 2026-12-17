"""One ECS Fargate service of this repository.

Every service runs the same way: an arm64 task with one container named "app", logs in
/rag/<stage>/<name>, private subnets, a deployment circuit breaker with rollback, and CPU scaling.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_logs as logs
from constructs import Construct

from rag_infra.config import DeployConfig

if TYPE_CHECKING:
    from rag_infra.stacks.platform import PlatformStack


class FargateApp(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        platform: PlatformStack,
        config: DeployConfig,
        name: str,
        image: ecs.ContainerImage,
        cpu: int,
        memory_mib: int,
        environment: Mapping[str, str],
        port: int,
        port_name: str,
        app_protocol: ecs.AppProtocol,
        security_group: ec2.ISecurityGroup,
        service_connect: ecs.ServiceConnectProps | None = None,
        command: Sequence[str] | None = None,
        health_check: ecs.HealthCheck | None = None,
        stop_timeout: Duration = Duration.seconds(30),
        desired_count: int = 2,
        max_count: int = 6,
    ) -> None:
        super().__init__(scope, construct_id)
        self.log_group = log_group = logs.LogGroup(
            self,
            "Logs",
            log_group_name=f"/rag/{config.stage}/{name}",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.RETAIN if config.is_prod else RemovalPolicy.DESTROY,
        )
        self.task_definition = ecs.FargateTaskDefinition(
            self,
            "Task",
            family=config.name(name),
            cpu=cpu,
            memory_limit_mib=memory_mib,
            runtime_platform=ecs.RuntimePlatform(
                cpu_architecture=ecs.CpuArchitecture.ARM64,
                operating_system_family=ecs.OperatingSystemFamily.LINUX,
            ),
        )
        self.container = self.task_definition.add_container(
            "app",
            container_name="app",
            image=image,
            command=list(command) if command else None,
            environment={
                "ENVIRONMENT": config.environment,
                "AWS_REGION": Stack.of(self).region,
                "LOG_LEVEL": "INFO",
                **environment,
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="app", log_group=log_group),
            port_mappings=[ecs.PortMapping(name=port_name, container_port=port, app_protocol=app_protocol)],
            # SIGTERM starts the server's graceful stop; this must be longer than its grace period.
            stop_timeout=stop_timeout,
            health_check=health_check,
        )
        self.service = ecs.FargateService(
            self,
            "Service",
            cluster=platform.cluster,
            task_definition=self.task_definition,
            desired_count=desired_count,
            min_healthy_percent=100,
            security_groups=[security_group],
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            service_connect_configuration=service_connect,
        )
        scaling = self.service.auto_scale_task_count(min_capacity=desired_count, max_capacity=max_count)
        scaling.scale_on_cpu_utilization("Cpu", target_utilization_percent=60)
        # TODO: also scale on the Service Connect proxy's request count once there is traffic to size it.

    @property
    def task_role(self):  # noqa: ANN201 - iam.IRole
        return self.task_definition.task_role
