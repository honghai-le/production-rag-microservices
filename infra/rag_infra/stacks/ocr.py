"""rag-ocr: the ms-ocr Lambda (Claude reads each page image; Textract when that fails)."""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

from rag_infra.assets import python_lambda_code
from rag_infra.components import PythonLambda, claude_on_bedrock
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack


class OcrStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        ocr = PythonLambda(
            self,
            "Ocr",
            config=config,
            function_name="ms-ocr",
            code=python_lambda_code("ms-ocr", files=["handler.py", "src"]),
            memory_mib=3008,
            timeout=Duration.seconds(900),
            # Pages are read in parallel inside one call; this caps the Bedrock load of a burst of scans.
            reserved_concurrency=20,
            environment={
                "OCR_MODEL_ID": "anthropic.claude-opus-5-5",
                "OCR_EFFORT": "medium",
                "OCR_FALLBACK": "textract",
                "RENDER_DPI": "200",
                "PAGE_CONCURRENCY": "4",
                "MAX_PAGES": "200",
            },
        )
        self.function = ocr.function
        platform.raw_bucket.grant_read(self.function)
        platform.derived_bucket.grant_read_write(self.function)
        self.function.add_to_role_policy(claude_on_bedrock())
        self.function.add_to_role_policy(iam.PolicyStatement(actions=["textract:AnalyzeDocument"], resources=["*"]))
