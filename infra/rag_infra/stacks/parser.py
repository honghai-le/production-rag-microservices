"""rag-parser: the ms-parser Lambda, a container image (LibreOffice for .doc files needs x86-64)."""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from constructs import Construct

from rag_infra.assets import lambda_image
from rag_infra.components import PythonLambda
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class ParserStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        parser = PythonLambda(
            self,
            "Parser",
            config=config,
            function_name="ms-parser",
            code=lambda_image("ms-parser"),
            memory_mib=3008,
            timeout=Duration.seconds(900),
            ephemeral_storage_mib=4096,  # LibreOffice profile and converted files
            environment={"MIN_CHARS_PER_PAGE": "50", "MAX_BAD_CHAR_RATIO": "0.1", "MAX_FILE_MB": "100"},
        )
        self.function = parser.function
        platform.raw_bucket.grant_read(self.function)
        platform.derived_bucket.grant_read_write(self.function)
