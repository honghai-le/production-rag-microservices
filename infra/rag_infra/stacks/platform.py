"""rag-platform: what every service shares.

The network, the ECS cluster and its Service Connect namespace, the security groups other stacks
open ports to, the document buckets the ingestion Lambdas pass between them, the case event bus and
the AppConfig profiles that ms-routing, ms-orchestrator, ms-query-translator and
ms-site-interaction-mcp read, with the feature flags. Also the public load balancer: a service stack
adds a target group and a listener rule to it. Keeping the load balancer next to the security groups
it opens ports to keeps those rules in one stack.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_appconfig as appconfig
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_events as events
from aws_cdk import aws_s3 as s3
from constructs import Construct

from rag_infra.assets import REPO_ROOT
from rag_infra.config import DeployConfig


class PlatformStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, config: DeployConfig, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.config = config
        self.vpc = self._vpc(config)

        self.cluster = ecs.Cluster(
            self,
            "Cluster",
            cluster_name=f"rag-{config.stage}",
            vpc=self.vpc,
            container_insights_v2=ecs.ContainerInsights.ENHANCED,
        )
        # Service Connect names (routing:50051, retriever:50051, ...) resolve inside this namespace only.
        self.cluster.add_default_cloud_map_namespace(name=f"{config.stage}.rag.internal", use_for_service_connect=True)

        # Created here, not in the stacks that use them, so the stacks that open ports to them come first.
        self.chatbot_security_group = ec2.SecurityGroup(
            self, "ChatbotTasks", vpc=self.vpc, description="ms-chatbot tasks: client of every gRPC service"
        )
        self.ingestion_security_group = ec2.SecurityGroup(
            self, "IngestionFunctions", vpc=self.vpc, description="ms-ingestion Lambda functions in the VPC"
        )

        self.public_listener = self._public_load_balancer(config)

        # Shared by the ingestion step functions and the processing Lambdas (parser, ocr, chunking, embedder).
        self.raw_bucket = self._bucket("Raw", f"rag-{config.stage}-raw-{self.account}", versioned=True)
        self.derived_bucket = self._bucket("Derived", f"rag-{config.stage}-derived-{self.account}")

        # ms-chatbot publishes HandoffRequested here; the case system subscribes with its own rule.
        self.case_bus = events.EventBus(self, "CaseBus", event_bus_name=f"rag-{config.stage}-cases")

        self._appconfig(config)

    def _vpc(self, config: DeployConfig) -> ec2.IVpc:
        vpc_id = self.node.try_get_context("vpc_id")
        if vpc_id:
            # An existing VPC: needs private subnets with a NAT route and the account and Region set.
            return ec2.Vpc.from_lookup(self, "Vpc", vpc_id=str(vpc_id))
        vpc = ec2.Vpc(
            self,
            "Vpc",
            vpc_name=f"rag-{config.stage}",
            max_azs=3 if config.is_prod else 2,
            nat_gateways=3 if config.is_prod else 1,
            subnet_configuration=[
                ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24),
                ec2.SubnetConfiguration(name="private", subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS, cidr_mask=20),
            ],
        )
        vpc.add_gateway_endpoint("S3", service=ec2.GatewayVpcEndpointAwsService.S3)
        vpc.add_gateway_endpoint("DynamoDb", service=ec2.GatewayVpcEndpointAwsService.DYNAMODB)
        # TODO: interface endpoints (ECR, logs, secrets manager, bedrock-runtime) to keep that traffic off the NAT.
        return vpc

    def _public_load_balancer(self, config: DeployConfig) -> elbv2.ApplicationListener:
        alb = elbv2.ApplicationLoadBalancer(
            self,
            "PublicLoadBalancer",
            vpc=self.vpc,
            internet_facing=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            # An SSE answer is one long response: the idle timeout must outlast the gaps between
            # events (ms-chatbot sends a ping every SSE_PING_SECONDS) and should cover a slow answer.
            idle_timeout=Duration.seconds(300),
            drop_invalid_header_fields=True,
        )
        alb.add_redirect()
        listener = alb.add_listener(
            "Https",
            port=443,
            protocol=elbv2.ApplicationProtocol.HTTPS,
            certificates=[elbv2.ListenerCertificate.from_arn(config.certificate_arn)],
            ssl_policy=elbv2.SslPolicy.RECOMMENDED_TLS,
            default_action=elbv2.ListenerAction.fixed_response(
                404, content_type="text/plain", message_body="not found"
            ),
        )
        # TODO: AWS WAF web ACL (rate limit per IP, managed rule groups) on this load balancer.
        CfnOutput(self, "PublicLoadBalancerDns", value=alb.load_balancer_dns_name)
        return listener

    def _bucket(self, construct_id: str, name: str, *, versioned: bool = False) -> s3.Bucket:
        return s3.Bucket(
            self,
            construct_id,
            bucket_name=name,
            encryption=s3.BucketEncryption.KMS_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            versioned=versioned,
            removal_policy=RemovalPolicy.RETAIN,
        )

    def _appconfig(self, config: DeployConfig) -> None:
        """Profiles routing-policy, assistant-scope and browser-sites, from the files the images also carry.

        Editing a profile in AppConfig changes behaviour without a new image; the next `cdk deploy`
        puts the file version back, so make lasting changes in the file. The feature-flags profile is
        the exception: flags are meant to be switched in AppConfig, and the file holds their starting
        values only.
        """
        self.appconfig_application_name = f"rag-{config.stage}"
        self.appconfig_environment_name = config.stage
        application = appconfig.Application(self, "AppConfig", application_name=self.appconfig_application_name)
        environment = appconfig.Environment(
            self, "AppConfigEnvironment", application=application, environment_name=self.appconfig_environment_name
        )
        rollout = appconfig.DeploymentStrategy(
            self,
            "AppConfigRollout",
            deployment_strategy_name=f"rag-{config.stage}-linear",
            rollout_strategy=appconfig.RolloutStrategy.linear(
                growth_factor=25,
                deployment_duration=Duration.minutes(4),
                final_bake_time=Duration.minutes(5),
            ),
        )
        profiles = {
            "RoutingPolicy": ("routing-policy", REPO_ROOT / "config" / "policy.yaml"),
            "AssistantScope": ("assistant-scope", REPO_ROOT / "config" / "scope.yaml"),
            # The sites the browser MCP may open. Its DNS allowlist is built from the file at synth time,
            # so a site added only here stays unreachable: edit the file and deploy.
            "BrowserSites": ("browser-sites", REPO_ROOT / "config" / "sites.yaml"),
        }
        for construct_id, (name, path) in profiles.items():
            appconfig.HostedConfiguration(
                self,
                construct_id,
                application=application,
                name=name,
                content=appconfig.ConfigurationContent.from_file(str(path), "application/x-yaml"),
                deploy_to=[environment],
                deployment_strategy=rollout,
                # TODO: a JSON Schema validator per profile, so a bad edit is refused before rollout.
            )
        # Switched in AppConfig, not in the file: ms-orchestrator reads orchestrator_agent_planner on every
        # turn, so a strategy change needs no image and no restart. A deploy that changes the file rolls
        # the file's values out again.
        appconfig.HostedConfiguration(
            self,
            "FeatureFlags",
            application=application,
            name="feature-flags",
            type=appconfig.ConfigurationType.FEATURE_FLAGS,
            content=appconfig.ConfigurationContent.from_file(
                str(REPO_ROOT / "config" / "feature-flags.json"), "application/json"
            ),
            deploy_to=[environment],
            deployment_strategy=rollout,
        )
        self.appconfig_application_arn = self.format_arn(
            service="appconfig", resource="application", resource_name=application.application_id
        )

    def appconfig_read_arns(self) -> list[str]:
        """Resources the AppConfig Data calls of a reader need."""
        return [f"{self.appconfig_application_arn}/*", self.appconfig_application_arn]
