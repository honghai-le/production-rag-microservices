"""rag-embedder: the ms-embedder Lambda and its embedding cache.

Called by the ingestion state machine (chunks) and by ms-retriever (queries).
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct

from rag_infra.assets import python_lambda_code
from rag_infra.components import PythonLambda, foundation_model
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

EMBED_MODEL_ID = "cohere.embed-v4:0"
EMBED_DIMENSIONS = {256, 512, 1024, 1536}


class EmbedderStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, platform: PlatformStack, config: DeployConfig, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        # Must match the knn_vector dimension of the index mapping; changing it means a full reindex.
        dimension = int(self.node.try_get_context("embed_dimension") or 1024)
        if dimension not in EMBED_DIMENSIONS:
            raise ValueError(f"embed_dimension must be one of {sorted(EMBED_DIMENSIONS)}, not {dimension}")

        cache = dynamodb.TableV2(
            self,
            "Cache",
            table_name=f"rag-{config.stage}-embedding-cache",
            partition_key=dynamodb.Attribute(name="cache_key", type=dynamodb.AttributeType.STRING),
            billing=dynamodb.Billing.on_demand(),
            time_to_live_attribute="expires_at",
            encryption=dynamodb.TableEncryptionV2.aws_managed_key(),
            # A cache: it can be rebuilt by embedding again.
            removal_policy=RemovalPolicy.DESTROY,
        )
        embedder = PythonLambda(
            self,
            "Embedder",
            config=config,
            function_name="ms-embedder",
            code=python_lambda_code("ms-embedder", files=["handler.py", "src"]),
            memory_mib=1024,
            timeout=Duration.seconds(600),
            environment={
                "EMBED_MODEL_ID": EMBED_MODEL_ID,
                "EMBED_DIMENSION": str(dimension),
                "BATCH_SIZE": "48",
                "MAX_RETRIES": "5",
                "MAX_QUERY_TEXTS": "8",
                "CACHE_TABLE": cache.table_name,
            },
        )
        # TODO: provisioned concurrency on an alias if cold starts show up in chat latency.
        self.function = embedder.function
        platform.derived_bucket.grant_read_write(self.function)
        cache.grant_read_write_data(self.function)
        self.function.add_to_role_policy(foundation_model(self, EMBED_MODEL_ID, "bedrock:InvokeModel"))
