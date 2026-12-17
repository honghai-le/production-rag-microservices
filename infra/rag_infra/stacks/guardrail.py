"""rag-guardrail: gRPC on Service Connect as guardrail:50051, and ScanContent behind an internal ALB.

ms-chatbot calls it through Service Connect. The ingestion Lambdas cannot use Service Connect, so
the internal load balancer forwards only ScanContent to the same tasks, over HTTPS (gRPC needs TLS
at an ALB).
"""

from __future__ import annotations

from typing import Any

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_iam as iam
from constructs import Construct

from rag_infra.components import GRPC_PORT, GrpcService, secrets_under
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

SCAN_CONTENT_PATH = "/rag.guardrail.v1.GuardrailService/ScanContent"


class GuardrailStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        service = GrpcService(
            self,
            "Service",
            platform=platform,
            config=config,
            service="ms-guardrail",
            discovery_name="guardrail",
            cpu=1024,
            memory_mib=4096,  # spaCy model of Presidio
            environment={
                "GUARDRAIL_ID": config.guardrail_id,
                "GUARDRAIL_VERSION": config.guardrail_version,
                "PII_LANGUAGE": "en",
                "GRPC_MAX_MESSAGE_BYTES": str(8 * 1024 * 1024),
                "VAULT_MONGO_URI_SECRET_ID": f"rag/{config.stage}/guardrail/vault",
                "VAULT_TTL_SECONDS": "7200",
            },
        )
        service.task_role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["bedrock:ApplyGuardrail"],
                resources=[self.format_arn(service="bedrock", resource="guardrail", resource_name="*")],
            )
        )
        service.task_role.add_to_principal_policy(secrets_under(self, f"rag/{config.stage}/guardrail/"))

        # ScanContent for the ingestion Lambdas.
        alb_security_group = ec2.SecurityGroup(
            self, "ScanLoadBalancerSecurityGroup", vpc=platform.vpc, description="ms-guardrail internal ALB"
        )
        alb_security_group.add_ingress_rule(
            platform.ingestion_security_group, ec2.Port.tcp(443), "ScanContent from ms-ingestion"
        )
        alb = elbv2.ApplicationLoadBalancer(
            self,
            "ScanLoadBalancer",
            vpc=platform.vpc,
            internet_facing=False,
            security_group=alb_security_group,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            idle_timeout=Duration.seconds(120),  # one scan of a large document runs up to a minute
        )
        listener = alb.add_listener(
            "Https",
            port=443,
            protocol=elbv2.ApplicationProtocol.HTTPS,
            certificates=[elbv2.ListenerCertificate.from_arn(config.certificate_arn)],
            ssl_policy=elbv2.SslPolicy.RECOMMENDED_TLS,
            open=False,
            # Every other method of the service stays unreachable here.
            default_action=elbv2.ListenerAction.fixed_response(
                404, content_type="text/plain", message_body="not found"
            ),
        )
        targets = elbv2.ApplicationTargetGroup(
            self,
            "ScanTargets",
            vpc=platform.vpc,
            port=GRPC_PORT,
            protocol=elbv2.ApplicationProtocol.HTTP,
            protocol_version=elbv2.ApplicationProtocolVersion.GRPC,
            target_type=elbv2.TargetType.IP,
            deregistration_delay=Duration.seconds(30),
            health_check=elbv2.HealthCheck(path="/grpc.health.v1.Health/Check", healthy_grpc_codes="0"),
            targets=[service.service.load_balancer_target(container_name="app", container_port=GRPC_PORT)],
        )
        listener.add_action(
            "ScanContent",
            priority=10,
            conditions=[elbv2.ListenerCondition.path_patterns([SCAN_CONTENT_PATH])],
            action=elbv2.ListenerAction.forward([targets]),
        )
        # The name must match the certificate: point it at the load balancer in a private hosted zone.
        # TODO: create that record here once the zone is known (context private_zone_id).
        self.scan_content_target = f"{config.guardrail_scan_host}:443"
        CfnOutput(self, "ScanLoadBalancerDns", value=alb.load_balancer_dns_name)
