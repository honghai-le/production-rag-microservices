"""Deploy settings from CDK context: cdk.json, then `-c key=value` or a local cdk.context.json.

cdk.context.json is not committed (this repository is public): account-specific values such as
certificate ARNs, domains and identity provider URLs go there or on the command line.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from aws_cdk import App

PLACEHOLDER = "replace-me"
# Stage -> Settings.ENVIRONMENT of every service.
ENVIRONMENTS = {"dev": "development", "stg": "staging", "prod": "production"}


PLANNER_MODES = ("split", "orchestrator")


def planner_mode(mode: str) -> str:
    if mode not in PLANNER_MODES:
        raise ValueError(f"planner_mode must be one of {PLANNER_MODES}, not {mode!r}")
    return mode


@dataclass(frozen=True)
class DeployConfig:
    stage: str
    # One ACM certificate for the HTTPS listeners (chat, ingestion's ScanContent path, both MCP servers).
    certificate_arn: str
    web_app_origin: str  # CORS of ms-chatbot
    admin_ui_origin: str  # CORS of the ingestion API and the landing bucket
    jwt_issuer: str
    jwt_audience: str
    jwt_jwks_url: str
    # Shared data stores, created outside this app (see README.md).
    opensearch_domain_arn: str
    opensearch_host: str
    guardrail_id: str  # Amazon Bedrock guardrail
    guardrail_version: str
    # Name covered by the certificate that resolves to ms-guardrail's internal load balancer.
    guardrail_scan_host: str
    # ms-retriever's MCP endpoint and its OAuth authorization server.
    mcp_domain: str
    mcp_internet_facing: bool
    mcp_issuer_url: str
    mcp_jwks_url: str
    mcp_audience: str
    # How ms-chatbot plans a turn: split (translator, then routing) or orchestrator (one call).
    planner_mode: str
    # ms-site-interaction-mcp's endpoint; it shares the MCP authorization server above.
    browser_mcp_domain: str
    browser_mcp_internet_facing: bool
    browser_mcp_audience: str
    missing: tuple[str, ...] = field(default=())

    @property
    def environment(self) -> str:
        return ENVIRONMENTS[self.stage]

    @property
    def is_prod(self) -> bool:
        return self.stage == "prod"

    def name(self, service: str) -> str:
        """Resource names carry the stage, so several stages can share an account."""
        return f"{self.stage}-{service}"

    @classmethod
    def from_context(cls, app: App) -> DeployConfig:
        stage = str(app.node.try_get_context("stage") or "dev")
        if stage not in ENVIRONMENTS:
            raise ValueError(f"stage must be one of {sorted(ENVIRONMENTS)}, not {stage!r}")
        missing: list[str] = []

        def value(key: str, default: str | None = None) -> str:
            found = app.node.try_get_context(key)
            if found not in (None, ""):
                return str(found)
            if default is not None:
                return default
            missing.append(key)
            return PLACEHOLDER

        return cls(
            stage=stage,
            certificate_arn=value("certificate_arn"),
            web_app_origin=value("web_app_origin"),
            admin_ui_origin=value("admin_ui_origin"),
            jwt_issuer=value("jwt_issuer"),
            jwt_audience=value("jwt_audience", "rag-chatbot"),
            jwt_jwks_url=value("jwt_jwks_url"),
            opensearch_domain_arn=value("opensearch_domain_arn"),
            opensearch_host=value("opensearch_host"),
            guardrail_id=value("guardrail_id"),
            guardrail_version=value("guardrail_version", "1"),
            guardrail_scan_host=value("guardrail_scan_host"),
            mcp_domain=value("mcp_domain"),
            mcp_internet_facing=value("mcp_internet_facing", "false").lower() == "true",
            mcp_issuer_url=value("mcp_issuer_url"),
            mcp_jwks_url=value("mcp_jwks_url"),
            mcp_audience=value("mcp_audience", "rag-knowledge-mcp"),
            planner_mode=planner_mode(value("planner_mode", "split")),
            browser_mcp_domain=value("browser_mcp_domain"),
            browser_mcp_internet_facing=value("browser_mcp_internet_facing", "false").lower() == "true",
            browser_mcp_audience=value("browser_mcp_audience", "site-interaction-mcp"),
            missing=tuple(missing),
        )
