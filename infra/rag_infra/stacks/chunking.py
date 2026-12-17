"""rag-chunking: the ms-chunking Lambda."""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from constructs import Construct

from rag_infra.assets import python_lambda_code
from rag_infra.components import PythonLambda
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class ChunkingStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        chunking = PythonLambda(
            self,
            "Chunking",
            config=config,
            function_name="ms-chunking",
            code=python_lambda_code("ms-chunking", files=["handler.py", "src"]),
            memory_mib=1024,
            timeout=Duration.seconds(300),
            environment={
                "TARGET_TOKENS": "512",
                "OVERLAP_TOKENS": "64",
                "MIN_TOKENS": "40",
                "PARENT_CHILD": "false",
                # Change it with any setting above: chunk IDs and the embedding cache key include it.
                "STRATEGY_VERSION": "chunking-2026-12-16.1",
            },
        )
        self.function = chunking.function
        platform.derived_bucket.grant_read_write(self.function)
