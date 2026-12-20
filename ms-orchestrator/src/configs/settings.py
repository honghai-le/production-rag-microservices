from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-orchestrator", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock and AppConfig.")

    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    # The same files as ms-routing (policy, scope) and ms-query-translator (scope, FAQ).
    POLICY_SOURCE: Literal["file", "appconfig"] = Field(
        default="file",
        description="Where the routing policy comes from: the bundled config/policy.yaml or AWS AppConfig.",
    )
    POLICY_FILE: str = Field(default="config/policy.yaml", description="Policy file when POLICY_SOURCE=file.")
    SCOPE_SOURCE: Literal["file", "appconfig"] = Field(
        default="file",
        description="Where the assistant scope comes from: the bundled config/scope.yaml or AWS AppConfig.",
    )
    SCOPE_FILE: str = Field(default="config/scope.yaml", description="Scope file when SCOPE_SOURCE=file.")
    FAQ_SOURCE: Literal["file"] = Field(
        default="file",
        description="Where the FAQ comes from. Only the bundled config/faq.yaml for now; a database later.",
    )
    FAQ_FILE: str = Field(default="config/faq.yaml", description="FAQ file when FAQ_SOURCE=file.")
    APPCONFIG_APPLICATION: str = Field(default="rag", description="AppConfig application.")
    APPCONFIG_ENVIRONMENT: str = Field(default="dev", description="AppConfig environment.")
    POLICY_PROFILE: str = Field(default="routing-policy", description="AppConfig profile of the policy.")
    SCOPE_PROFILE: str = Field(default="assistant-scope", description="AppConfig profile of the scope.")
    CONFIG_REFRESH_SECONDS: int = Field(
        default=60, description="How often the policy, scope, FAQ and feature flags are reloaded."
    )
    FEATURE_FLAGS_SOURCE: Literal["env", "appconfig"] = Field(
        default="env",
        description=(
            "env: PLANNER_STRATEGY picks the planner (local). appconfig: the feature flag "
            "orchestrator_agent_planner picks it on every turn, and PLANNER_STRATEGY applies when it can't be read."
        ),
    )
    FEATURE_FLAGS_PROFILE: str = Field(default="feature-flags", description="AppConfig feature-flag profile.")

    PLANNER_STRATEGY: Literal["single", "agent"] = Field(
        default="agent",
        description=(
            "single: one Haiku call, from the prompt alone. agent: Sonnet in a bounded loop that may check "
            "the knowledge base (ms-retriever) before it submits the plan. The switch locally; deployed, the "
            "default when the feature flag is unset or unreadable. Both planners are built either way."
        ),
    )
    PLANNER_THINKING_DISPLAY: Literal["summarized", "omitted"] = Field(
        default="summarized", description="Both strategies. summarized returns a reasoning summary, which is logged."
    )
    PLANNER_MAX_RETRIES: int = Field(default=1, description="SDK retries on throttling and 5xx, per model call.")

    # Single strategy.
    PLANNER_MODEL_ID: str = Field(default="anthropic.claude-haiku-5-5", description="Claude model on Bedrock.")
    PLANNER_EFFORT: Literal["low", "medium", "high"] = Field(default="medium", description="Claude effort level.")
    PLANNER_MAX_TOKENS: int = Field(default=8000, description="Output limit per call, thinking included.")
    PLANNER_TIMEOUT_SECONDS: float = Field(
        default=10.0,
        description="Timeout of the model call. Keep it under ms-chatbot's ORCHESTRATOR_TIMEOUT_SECONDS.",
    )

    # Agent strategy.
    AGENT_MODEL_ID: str = Field(default="anthropic.claude-sonnet-5-5", description="Claude model on Bedrock.")
    AGENT_FALLBACK_MODEL_ID: str = Field(
        default="anthropic.claude-opus-5-5",
        description=(
            "Model that retries a refused call (client-side middleware; Bedrock has no server-side fallbacks). "
            "It must accept mid-conversation system messages. Empty: a refusal hands the turn off."
        ),
    )
    AGENT_EFFORT: Literal["low", "medium", "high", "xhigh", "max"] = Field(
        default="medium", description="Claude effort level. Sonnet 5.5's own default is high; sweep it on the evals."
    )
    AGENT_MAX_TOKENS: int = Field(default=16000, description="Output limit per call, thinking included.")
    AGENT_MAX_MODEL_CALLS: int = Field(
        default=3, ge=2, description="Model calls per turn. Every call but the last may check the knowledge base."
    )
    AGENT_CALL_TIMEOUT_SECONDS: float = Field(default=15.0, description="Timeout of one model call.")
    AGENT_DEADLINE_SECONDS: float = Field(
        default=25.0,
        description="Time for the whole loop. Keep it under ms-chatbot's ORCHESTRATOR_TIMEOUT_SECONDS.",
    )
    AGENT_SUBMIT_RESERVE_SECONDS: float = Field(
        default=8.0, description="When less time than this is left, the next reply is told to submit."
    )
    RETRIEVER_TARGET: str = Field(default="retriever:50051", description="ms-retriever gRPC address.")
    PROBE_TIMEOUT_SECONDS: float = Field(default=3.0, description="Timeout of one knowledge lookup.")
    PROBE_TOP_N: int = Field(default=5, description="Passages fetched per lookup; only their titles reach the model.")
    PROBE_MAX_CALLS: int = Field(default=4, description="Knowledge lookups per turn, across all model calls.")
    MAX_QUESTIONS: int = Field(default=3, description="Most simple questions returned for one message.")
    HISTORY_TURNS: int = Field(default=6, description="Recent turns shown to the model.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
