#!/usr/bin/env python3
"""The CDK app of the whole repository: one stack per service, plus rag-platform.

    cd infra
    cdk deploy rag-routing -c stage=dev     # one service (and the stacks it needs)
    cdk deploy --all -c stage=dev           # everything

The account and Region come from the CLI profile (CDK_DEFAULT_ACCOUNT, CDK_DEFAULT_REGION).
Nothing account-specific is committed: see README.md for the context values.
"""

from __future__ import annotations

import os

import aws_cdk as cdk

from rag_infra.config import DeployConfig
from rag_infra.stacks import (
    ChatbotStack,
    ChunkingStack,
    EmbedderStack,
    GuardrailStack,
    IngestionStack,
    OcrStack,
    OrchestratorStack,
    ParserStack,
    PlatformStack,
    QueryTranslatorStack,
    RetrieverStack,
    RoutingStack,
    SiteInteractionStack,
    ValidatorStack,
)

app = cdk.App()
config = DeployConfig.from_context(app)
env = cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=os.environ.get("CDK_DEFAULT_REGION"))


def stack_props(service: str) -> dict[str, object]:
    # Construct id rag-<service> is what `cdk deploy` takes; the CloudFormation name carries the stage.
    return {"stack_name": f"rag-{config.stage}-{service}", "env": env, "config": config}


platform = PlatformStack(app, "rag-platform", **stack_props("platform"))

# Ingestion: processing Lambdas first, then the service that runs them.
parser = ParserStack(app, "rag-parser", platform=platform, **stack_props("parser"))
ocr = OcrStack(app, "rag-ocr", platform=platform, **stack_props("ocr"))
chunking = ChunkingStack(app, "rag-chunking", platform=platform, **stack_props("chunking"))
embedder = EmbedderStack(app, "rag-embedder", platform=platform, **stack_props("embedder"))
guardrail = GuardrailStack(app, "rag-guardrail", platform=platform, **stack_props("guardrail"))
ingestion = IngestionStack(
    app,
    "rag-ingestion",
    platform=platform,
    parser=parser.function,
    ocr=ocr.function,
    chunking=chunking.function,
    embedder=embedder.function,
    guardrail_scan_target=guardrail.scan_content_target,
    **stack_props("ingestion"),
)
# GUARDRAIL_TARGET is a DNS name from context, not a reference: order the deploys by hand.
ingestion.add_stack_dependency(guardrail)

# Serving: the gRPC services, then the chatbot that calls them by Service Connect name.
QueryTranslatorStack(app, "rag-query-translator", platform=platform, **stack_props("query-translator"))
RoutingStack(app, "rag-routing", platform=platform, **stack_props("routing"))
# ms-chatbot calls this one instead of the two above when the context value planner_mode is
# orchestrator. All three stay deployed, so switching modes changes one value.
orchestrator = OrchestratorStack(app, "rag-orchestrator", platform=platform, **stack_props("orchestrator"))
RetrieverStack(
    app,
    "rag-retriever",
    platform=platform,
    embedder=embedder.function,
    # The orchestrator's agent checks coverage before it plans (rag-retriever then deploys after it).
    callers={"ms-orchestrator": orchestrator.security_group},
    **stack_props("retriever"),
)
ValidatorStack(app, "rag-validator", platform=platform, **stack_props("validator"))
ChatbotStack(app, "rag-chatbot", platform=platform, **stack_props("chatbot"))

# Tools for agents: the browser MCP server (ms-retriever's MCP endpoint is in rag-retriever).
SiteInteractionStack(app, "rag-site-interaction", platform=platform, **stack_props("site-interaction"))

for key in config.missing:
    cdk.Annotations.of(platform).add_warning_v2(
        f"rag:context:{key}", f"Context value '{key}' is not set: the placeholder is deployed. Pass -c {key}=..."
    )

cdk.Tags.of(app).add("project", "rag")
cdk.Tags.of(app).add("stage", config.stage)
app.synth()
