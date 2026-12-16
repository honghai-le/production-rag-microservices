from __future__ import annotations

import asyncio

import boto3

from src.domains import Policy


class AppConfigPolicyLoader:
    """AWS AppConfig validates the policy and rolls it out gradually, with automatic rollback."""

    def __init__(self, *, application: str, environment: str, profile: str, region: str) -> None:
        self._client = boto3.client("appconfigdata", region_name=region)
        self._identifiers = {
            "ApplicationIdentifier": application,
            "EnvironmentIdentifier": environment,
            "ConfigurationProfileIdentifier": profile,
        }
        self._token: str | None = None

    async def load(self) -> Policy | None:
        """The new policy, or None when AppConfig reports no change."""
        return await asyncio.to_thread(self._load)

    def _load(self) -> Policy | None:
        # TODO: start_configuration_session once, then get_latest_configuration with the token
        # (keep NextPollConfigurationToken). An empty Configuration means unchanged: return None.
        # Parse with parse_policy; wrap ClientError in DependencyUnavailableError.
        raise NotImplementedError
