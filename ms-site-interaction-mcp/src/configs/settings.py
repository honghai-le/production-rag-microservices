from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Tool tags that are off unless listed in ENABLED_TOOL_TAGS.
OPTIONAL_TOOL_TAGS = frozenset({"javascript", "devtools", "vision", "files"})


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-site-interaction-mcp", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of AgentCore, DynamoDB and AppConfig.")

    # MCP endpoint: streamable HTTP, stateless, OAuth-protected (like ms-retriever's MCP presenter).
    MCP_PORT: int = Field(default=8080, description="Port of the MCP app (uvicorn --port).")
    MCP_PATH: str = Field(default="/mcp", description="Path of the MCP endpoint.")
    MCP_BASE_URL: str = Field(
        default="", description="Public root URL of this server, e.g. https://host (no /mcp): OAuth metadata."
    )
    MCP_ISSUER_URL: str = Field(default="", description="OAuth authorization server that issues the tokens.")
    MCP_JWKS_URL: str = Field(default="", description="Where that server publishes its signing keys.")
    MCP_AUDIENCE: str = Field(default="", description="Expected aud claim of an access token.")
    MCP_REQUIRED_SCOPES: list[str] = Field(default=["browser:use"], description="Scopes every call needs.")
    MCP_TENANT_CLAIM: str = Field(default="tenant", description="Token claim that holds the caller's tenant.")
    MCP_AUTH_MODE: Literal["jwt", "none"] = Field(
        default="jwt",
        description="none is for local runs only and is refused unless BROWSER_BACKEND=local.",
    )
    MCP_ALLOWED_HOSTS: list[str] = Field(
        default=[], description="Host headers accepted (JSON list): the load balancer's host names."
    )
    MCP_ALLOWED_ORIGINS: list[str] = Field(default=[], description="Origin headers accepted (JSON list).")
    MCP_REQUEST_STATE_KEY: str = Field(
        default="",
        description="Key (32+ bytes) that seals the approval round trip, the same in every task (a secret).",
    )
    MCP_REQUEST_STATE_PREVIOUS_KEY: str = Field(
        default="", description="The key before a rotation: still opens round trips sealed with it, never seals."
    )

    @property
    def request_state_keys(self) -> list[bytes]:
        """Sealing key first, then the previous one."""
        return [key.encode() for key in (self.MCP_REQUEST_STATE_KEY, self.MCP_REQUEST_STATE_PREVIOUS_KEY) if key]
    MCP_RATE_LIMIT_PER_SECOND: float = Field(default=5.0, description="Tool calls per second per user, per task.")
    MCP_RATE_LIMIT_BURST: int = Field(default=20, description="Calls a user may make at once above the rate.")
    ENABLED_TOOL_TAGS: list[str] = Field(
        default=[], description="Optional tool groups to turn on: javascript, devtools, vision, files."
    )

    BROWSER_BACKEND: Literal["agentcore", "local"] = Field(
        default="agentcore", description="agentcore: AgentCore Browser. local: Chromium in this process (dev)."
    )
    AGENTCORE_BROWSER_ID: str = Field(default="", description="Id of the custom AgentCore browser (from infra).")
    BROWSER_VIEWPORT_WIDTH: int = Field(default=1280, description="Viewport width in pixels.")
    BROWSER_VIEWPORT_HEIGHT: int = Field(default=800, description="Viewport height in pixels.")
    LOCAL_HEADLESS: bool = Field(default=True, description="Run the local Chromium without a window.")
    CDP_CONNECT_TIMEOUT_SECONDS: float = Field(default=15.0, description="Time to attach to a browser.")
    ACTION_TIMEOUT_SECONDS: float = Field(default=10.0, description="Time a click, type or read may take.")
    NAVIGATION_TIMEOUT_SECONDS: float = Field(default=30.0, description="Time a page may take to load.")
    MAX_WAIT_SECONDS: float = Field(default=30.0, description="Longest wait browser_wait_for accepts.")
    DNS_TIMEOUT_SECONDS: float = Field(default=3.0, description="Time a host name lookup may take.")

    SESSION_STORE: Literal["dynamodb", "memory"] = Field(
        default="dynamodb", description="dynamodb shares sessions between tasks; memory is for local runs."
    )
    SESSION_TABLE: str = Field(default="", description="DynamoDB table of the sessions (from infra).")
    SESSION_IDLE_SECONDS: int = Field(default=900, description="A browser closes after this long without a call.")
    SESSION_MAX_SECONDS: int = Field(default=1800, description="A browser closes this long after it opened.")
    MAX_SESSIONS_PER_USER: int = Field(default=2, description="Browsers a user may have open at once.")

    SITE_POLICY_SOURCE: Literal["file", "appconfig"] = Field(
        default="file", description="Where the site list comes from: the bundled config/sites.yaml or AppConfig."
    )
    SITE_POLICY_FILE: str = Field(default="config/sites.yaml", description="Site list when SITE_POLICY_SOURCE=file.")
    APPCONFIG_APPLICATION: str = Field(default="rag", description="AppConfig application.")
    APPCONFIG_ENVIRONMENT: str = Field(default="dev", description="AppConfig environment.")
    SITE_POLICY_PROFILE: str = Field(default="browser-sites", description="AppConfig profile of the site list.")
    CONFIG_REFRESH_SECONDS: int = Field(default=60, description="How often the site list is reloaded.")

    MAX_SNAPSHOT_CHARS: int = Field(default=20000, description="Longest snapshot shown; browser_find covers the rest.")
    MAX_REFS: int = Field(default=1500, description="Most refs kept per snapshot (they are stored per session).")
    MAX_TEXT_CHARS: int = Field(default=20000, description="Longest text returned per call; offset pages through.")
    MAX_FIND_RESULTS: int = Field(default=30, description="Most lines browser_find returns.")
    MAX_EVENTS: int = Field(default=50, description="Console messages and requests kept per session (devtools).")
    UPLOAD_DIR: str = Field(default="", description="The only folder browser_file_upload reads from (files tag).")

    @property
    def viewport(self) -> dict[str, int]:
        return {"width": self.BROWSER_VIEWPORT_WIDTH, "height": self.BROWSER_VIEWPORT_HEIGHT}


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
