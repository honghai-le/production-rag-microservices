"""rag-site-interaction: ms-site-interaction-mcp, the browser MCP server for agents.

- The MCP server: Fargate tasks behind their own HTTPS load balancer (internal unless the context
  value browser_mcp_internet_facing is true), OAuth from the same authorization server as
  ms-retriever's MCP endpoint.
- The browser: an Amazon Bedrock AgentCore custom browser in VPC mode, in a VPC of its own. A Route 53
  Resolver DNS Firewall on that VPC answers only the names of config/sites.yaml, so the browser cannot
  reach other sites even if the server's checks were bypassed.
- Sessions: a DynamoDB table, keyed by owner (tenant#user) and handle, with a TTL.
- A secret that seals the approval round trip, the same in every task.
"""

from __future__ import annotations

import json
from typing import Any

import yaml
from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_route53resolver as resolver
from aws_cdk import aws_secretsmanager as secretsmanager
from constructs import Construct

from rag_infra.assets import REPO_ROOT, service_image
from rag_infra.components import FargateApp
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

MCP_PORT = 8080
SITES_FILE = REPO_ROOT / "config" / "sites.yaml"


def allowed_names(sites_file: str) -> list[str]:
    """DNS names the browser may resolve: the listed sites (with subdomains where allowed) and asset domains."""
    document = yaml.safe_load(open(sites_file, encoding="utf-8"))
    names: list[str] = []
    for site in document.get("sites", []):
        domain = str(site["domain"]).lower()
        names.append(domain)
        if site.get("include_subdomains", False):
            names.append(f"*.{domain}")
    for domain in document.get("asset_domains", []) or []:
        # Images, scripts and styles the listed sites load; their CDNs serve them from subdomains.
        names += [str(domain).lower(), f"*.{str(domain).lower()}"]
    if not names:
        raise ValueError(f"{sites_file} lists no sites")
    return sorted(set(names))


class SiteInteractionStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        browser = self._browser(config)
        sessions = dynamodb.Table(
            self,
            "Sessions",
            table_name=config.name("browser-sessions"),
            partition_key=dynamodb.Attribute(name="owner", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="handle", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            encryption=dynamodb.TableEncryption.AWS_MANAGED,
            # Sessions live 30 minutes at most: nothing here is worth keeping.
            removal_policy=RemovalPolicy.DESTROY,
        )
        # TODO: a stream on TTL deletes and a small Lambda that stops the browser session of each expired
        # record. Today an expired session's browser stops at its own timeout (session_timeout_seconds).
        request_state = secretsmanager.Secret(
            self,
            "RequestStateKey",
            secret_name=f"rag/{config.stage}/site-interaction/request-state",
            description="Seals the approval round trip of ms-site-interaction-mcp. Rotate via previous.",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template=json.dumps({"previous": ""}),
                generate_string_key="current",
                password_length=64,
                exclude_punctuation=True,
            ),
        )

        mcp = self._mcp(platform, config, browser, sessions)
        mcp.container.add_secret("MCP_REQUEST_STATE_KEY", ecs.Secret.from_secrets_manager(request_state, "current"))
        mcp.container.add_secret(
            "MCP_REQUEST_STATE_PREVIOUS_KEY", ecs.Secret.from_secrets_manager(request_state, "previous")
        )
        role = mcp.task_role
        sessions.grant_read_write_data(role)
        role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=[
                    "bedrock-agentcore:StartBrowserSession",
                    "bedrock-agentcore:GetBrowserSession",
                    "bedrock-agentcore:StopBrowserSession",
                ],
                resources=[browser.attr_browser_arn],
            )
        )
        # The CDP WebSocket. This action has no resource type, so it cannot be scoped to the browser.
        role.add_to_principal_policy(
            iam.PolicyStatement(actions=["bedrock-agentcore:ConnectBrowserAutomationStream"], resources=["*"])
        )
        role.add_to_principal_policy(
            iam.PolicyStatement(
                actions=["appconfig:StartConfigurationSession", "appconfig:GetLatestConfiguration"],
                resources=platform.appconfig_read_arns(),
            )
        )

    def _browser(self, config: DeployConfig) -> agentcore.CfnBrowserCustom:
        """The custom browser in a VPC of its own, whose DNS answers only the allowed names."""
        vpc = ec2.Vpc(
            self,
            "BrowserVpc",
            ip_addresses=ec2.IpAddresses.cidr("10.64.0.0/16"),  # apart from rag-platform's VPC
            max_azs=2,
            nat_gateways=2 if config.is_prod else 1,
            subnet_configuration=[
                ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24),
                ec2.SubnetConfiguration(name="browser", subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS, cidr_mask=22),
            ],
        )
        security_group = ec2.SecurityGroup(
            self, "BrowserSessions", vpc=vpc, description="AgentCore browser sessions: outbound only, by NAT"
        )

        allowed = resolver.CfnFirewallDomainList(
            self, "AllowedSites", name=config.name("browser-allowed-sites"), domains=allowed_names(str(SITES_FILE))
        )
        everything = resolver.CfnFirewallDomainList(
            self, "EveryName", name=config.name("browser-every-name"), domains=["*"]
        )
        rules = resolver.CfnFirewallRuleGroup(
            self,
            "BrowserDnsRules",
            name=config.name("browser-dns"),
            firewall_rules=[
                resolver.CfnFirewallRuleGroup.FirewallRuleProperty(
                    firewall_domain_list_id=allowed.attr_id, priority=100, action="ALLOW"
                ),
                resolver.CfnFirewallRuleGroup.FirewallRuleProperty(
                    firewall_domain_list_id=everything.attr_id,
                    priority=200,
                    action="BLOCK",
                    block_response="NXDOMAIN",
                ),
            ],
        )
        resolver.CfnFirewallRuleGroupAssociation(
            self,
            "BrowserDns",
            name=config.name("browser-dns"),
            firewall_rule_group_id=rules.attr_id,
            vpc_id=vpc.vpc_id,
            priority=101,
        )
        # TODO: names alone do not stop a page from reaching an IP address directly. Add an AWS Network
        # Firewall on the NAT path with the same allowlist by TLS SNI, and drop traffic to raw IPs.
        # TODO: check, with Resolver query logs, which names the managed browser itself resolves in VPC
        # mode, and add them to asset_domains in config/sites.yaml.

        return agentcore.CfnBrowserCustom(
            self,
            "Browser",
            name=f"rag_{config.stage}_site_browser",  # letters, digits and underscores
            description="Browser of ms-site-interaction-mcp: allowed sites only, no recording.",
            network_configuration=agentcore.CfnBrowserCustom.BrowserNetworkConfigurationProperty(
                network_mode="VPC",
                vpc_config=agentcore.CfnBrowserCustom.VpcConfigProperty(
                    security_groups=[security_group.security_group_id],
                    subnets=vpc.select_subnets(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS).subnet_ids,
                ),
            ),
            # No recording_config: a recording would keep what users type and see.
            # TODO: enterprise_policies (type MANAGED, an S3 location) with the browser policies that
            # turn off autofill and the password manager, once the expected file format is confirmed.
        )

    def _mcp(
        self,
        platform: PlatformStack,
        config: DeployConfig,
        browser: agentcore.CfnBrowserCustom,
        sessions: dynamodb.Table,
    ) -> FargateApp:
        security_group = ec2.SecurityGroup(
            self, "McpTasks", vpc=platform.vpc, description="ms-site-interaction-mcp tasks"
        )
        mcp = FargateApp(
            self,
            "Mcp",
            platform=platform,
            config=config,
            name="ms-site-interaction-mcp",
            image=service_image("ms-site-interaction-mcp"),
            command=[
                "uvicorn", "src.presenters.mcp.app:create_app", "--factory",
                "--host", "0.0.0.0", "--port", str(MCP_PORT),
            ],
            cpu=512,
            memory_mib=1024,
            environment={
                "MCP_PORT": str(MCP_PORT),
                "MCP_PATH": "/mcp",
                "MCP_AUTH_MODE": "jwt",
                "MCP_BASE_URL": f"https://{config.browser_mcp_domain}",
                "MCP_ISSUER_URL": config.mcp_issuer_url,
                "MCP_JWKS_URL": config.mcp_jwks_url,
                "MCP_AUDIENCE": config.browser_mcp_audience,
                "MCP_ALLOWED_HOSTS": json.dumps([config.browser_mcp_domain]),
                "MCP_ALLOWED_ORIGINS": "[]",
                "ENABLED_TOOL_TAGS": "[]",  # optional tools stay off
                "BROWSER_BACKEND": "agentcore",
                "AGENTCORE_BROWSER_ID": browser.attr_browser_id,
                "SESSION_STORE": "dynamodb",
                "SESSION_TABLE": sessions.table_name,
                "SESSION_IDLE_SECONDS": "900",
                "SESSION_MAX_SECONDS": "1800",
                "MAX_SESSIONS_PER_USER": "2",
                "SITE_POLICY_SOURCE": "appconfig",
                "APPCONFIG_APPLICATION": platform.appconfig_application_name,
                "APPCONFIG_ENVIRONMENT": platform.appconfig_environment_name,
                "SITE_POLICY_PROFILE": "browser-sites",
                "CONFIG_REFRESH_SECONDS": "60",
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
            internet_facing=config.browser_mcp_internet_facing,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=(
                    ec2.SubnetType.PUBLIC if config.browser_mcp_internet_facing else ec2.SubnetType.PRIVATE_WITH_EGRESS
                )
            ),
            idle_timeout=Duration.seconds(300),  # a tool call may load pages for a minute or more
        )
        listener = alb.add_listener(
            "Https",
            port=443,
            protocol=elbv2.ApplicationProtocol.HTTPS,
            certificates=[elbv2.ListenerCertificate.from_arn(config.certificate_arn)],
            ssl_policy=elbv2.SslPolicy.RECOMMENDED_TLS,
            open=config.browser_mcp_internet_facing,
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
        CfnOutput(self, "BrowserId", value=browser.attr_browser_id)
        return mcp
