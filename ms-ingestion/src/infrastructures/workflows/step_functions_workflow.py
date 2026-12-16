"""WorkflowPort adapter: AWS Step Functions (standard workflow)."""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError

logger = logging.getLogger(__name__)


class StepFunctionsWorkflow:
    def __init__(self, state_machine_arn: str, *, region: str) -> None:
        self._sfn = boto3.client("stepfunctions", region_name=region)
        self._arn = state_machine_arn

    def start(self, name: str, payload: dict[str, Any]) -> str | None:
        try:
            response = self._sfn.start_execution(stateMachineArn=self._arn, name=name, input=json.dumps(payload))
        except self._sfn.exceptions.ExecutionAlreadyExists:
            # Execution names are unique per state machine: a repeated scan event cannot start a second run.
            logger.info("Execution already exists: name=%s", name)
            return None
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("The workflow could not be started.", cause=exc) from exc
        return str(response["executionArn"])
