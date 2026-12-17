"""rag-validator: gRPC on Service Connect as validator:50051, its review queue, and the nightly
live sample scoring (the evaluation CLI as a scheduled ECS task, same image)."""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from rag_infra.assets import service_image
from rag_infra.components import GrpcService, claude_on_bedrock
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class ValidatorStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        # Answers the judge doubts wait here for a person.
        review_queue = sqs.Queue(
            self,
            "ReviewQueue",
            queue_name=f"rag-{config.stage}-review",
            encryption=sqs.QueueEncryption.KMS_MANAGED,
            retention_period=Duration.days(14),
            enforce_ssl=True,
        )
        environment = {
            "JUDGE_MODEL_ID": "anthropic.claude-opus-5-5",
            "JUDGE_EFFORT": "medium",
            "REVIEW_QUEUE_URL": review_queue.queue_url,
            "METRICS_NAMESPACE": "Rag/Quality",
        }
        service = GrpcService(
            self,
            "Service",
            platform=platform,
            config=config,
            service="ms-validator",
            discovery_name="validator",
            cpu=512,
            memory_mib=1024,
            environment=environment,
            request_timeout=Duration.seconds(40),
        )
        service.task_role.add_to_principal_policy(claude_on_bedrock())
        # Quality metrics go out as embedded metric format in the logs: no CloudWatch permission needed.
        review_queue.grant_send_messages(service.task_role)

        # score-sample: the judge scores a sample of yesterday's answers, off the request path.
        job = ecs.FargateTaskDefinition(
            self,
            "ScoreSampleTask",
            family=config.name("ms-validator-score-sample"),
            cpu=512,
            memory_limit_mib=1024,
            runtime_platform=ecs.RuntimePlatform(
                cpu_architecture=ecs.CpuArchitecture.ARM64,
                operating_system_family=ecs.OperatingSystemFamily.LINUX,
            ),
        )
        job.add_container(
            "app",
            container_name="app",
            image=service_image("ms-validator"),  # same asset as the service: built once
            command=[
                "sh", "-c",
                "python -m src.presenters.cli.evaluation score-sample --date $(date -u -d yesterday +%F) --rate 0.05",
            ],
            environment={
                "ENVIRONMENT": config.environment,
                "AWS_REGION": self.region,
                "LOG_LEVEL": "INFO",
                **environment,
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="score-sample", log_group=service.app.log_group),
        )
        job.task_role.add_to_principal_policy(claude_on_bedrock())
        review_queue.grant_send_messages(job.task_role)
        # TODO: read access to the answers being sampled, once that store is chosen (see the README).
        events.Rule(
            self,
            "ScoreSampleSchedule",
            schedule=events.Schedule.cron(minute="0", hour="3"),  # UTC
            targets=[
                targets.EcsTask(
                    cluster=platform.cluster,
                    task_definition=job,
                    launch_type=ecs.LaunchType.FARGATE,
                    subnet_selection=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
                    security_groups=[service.security_group],
                )
            ],
        )
