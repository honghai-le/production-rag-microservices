"""A Python Lambda function of this repository: arm64, Python 3.13, its own log group."""

from __future__ import annotations

from collections.abc import Mapping

from aws_cdk import Duration, RemovalPolicy, Size
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

from rag_infra.config import DeployConfig


class PythonLambda(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: DeployConfig,
        function_name: str,
        code: lambda_.Code | lambda_.DockerImageCode,
        handler: str = "handler.handler",
        memory_mib: int = 512,
        timeout: Duration = Duration.seconds(60),
        environment: Mapping[str, str] | None = None,
        reserved_concurrency: int | None = None,
        ephemeral_storage_mib: int | None = None,
        vpc: ec2.IVpc | None = None,
        security_groups: list[ec2.ISecurityGroup] | None = None,
    ) -> None:
        super().__init__(scope, construct_id)
        name = config.name(function_name)
        log_group = logs.LogGroup(
            self,
            "Logs",
            log_group_name=f"/aws/lambda/{name}",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.RETAIN if config.is_prod else RemovalPolicy.DESTROY,
        )
        common = {
            "function_name": name,
            "memory_size": memory_mib,
            "timeout": timeout,
            "environment": {"ENVIRONMENT": config.environment, "LOG_LEVEL": "INFO", **(environment or {})},
            "reserved_concurrent_executions": reserved_concurrency,
            "ephemeral_storage_size": Size.mebibytes(ephemeral_storage_mib) if ephemeral_storage_mib else None,
            "log_group": log_group,
            "tracing": lambda_.Tracing.ACTIVE,
            "vpc": vpc,
            "vpc_subnets": ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS) if vpc else None,
            "security_groups": security_groups,
        }
        if isinstance(code, lambda_.DockerImageCode):
            # The image's CMD names the handler.
            self.function: lambda_.Function = lambda_.DockerImageFunction(
                self, "Function", code=code, architecture=lambda_.Architecture.X86_64, **common
            )
        else:
            self.function = lambda_.Function(
                self,
                "Function",
                code=code,
                handler=handler,
                runtime=lambda_.Runtime.PYTHON_3_13,
                architecture=lambda_.Architecture.ARM_64,
                **common,
            )
