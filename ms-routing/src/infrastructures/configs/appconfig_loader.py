from __future__ import annotations

import asyncio

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import ConfigUnavailableError


class AppConfigDocumentLoader:
    """A freeform AWS AppConfig profile. AppConfig validates it and rolls it out gradually, with rollback."""

    def __init__(self, *, application: str, environment: str, profile: str, region: str) -> None:
        self._client = boto3.client("appconfigdata", region_name=region)
        self._identifiers = {
            "ApplicationIdentifier": application,
            "EnvironmentIdentifier": environment,
            "ConfigurationProfileIdentifier": profile,
        }
        self._token: str | None = None

    async def load(self) -> str | None:
        """The new document, or None when AppConfig reports no change."""
        return await asyncio.to_thread(self._load)

    def _load(self) -> str | None:
        try:
            if self._token is None:
                session = self._client.start_configuration_session(
                    **self._identifiers, RequiredMinimumPollIntervalInSeconds=15
                )
                self._token = session["InitialConfigurationToken"]
            response = self._client.get_latest_configuration(ConfigurationToken=self._token)
        except (BotoCoreError, ClientError) as exc:
            self._token = None  # an expired token is replaced by a new session on the next load
            raise ConfigUnavailableError("AppConfig could not be read.", cause=exc) from exc
        self._token = response["NextPollConfigurationToken"]
        content = response["Configuration"].read()
        # An empty body means the deployed version has not changed since the last call.
        return content.decode("utf-8") if content else None
