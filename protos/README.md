# protos

gRPC contracts between the services. Users never call these: they reach `ms-chatbot` and `ms-ingestion` over REST and SSE.

| Contract | Server | Clients |
|---|---|---|
| [`rag/guardrail/v1`](rag/guardrail/v1/guardrail.proto) | ms-guardrail | ms-chatbot (Service Connect), ms-ingestion Lambdas (internal load balancer) |
| [`rag/query_translator/v1`](rag/query_translator/v1/query_translator.proto) | ms-query-translator | ms-chatbot |
| [`rag/routing/v1`](rag/routing/v1/routing.proto) | ms-routing | ms-chatbot |
| [`rag/orchestrator/v1`](rag/orchestrator/v1/orchestrator.proto) | ms-orchestrator | ms-chatbot, when `PLANNER_MODE=orchestrator`. It reuses messages of `rag.routing.v1` and `rag.query_translator.v1` |
| [`rag/retriever/v1`](rag/retriever/v1/retriever.proto) | ms-retriever | ms-chatbot (agents use its MCP presenter instead) |
| [`rag/validator/v1`](rag/validator/v1/validator.proto) | ms-validator | ms-chatbot |

The Lambda services (ms-ocr, ms-parser, ms-chunking, ms-embedder) have no `.proto`: Step Functions and the AWS SDK invoke them with JSON events. Their contracts are in each service's README and in [`docs/contracts/`](../docs/contracts).

## Rules

- **Package per service and major version:** `rag.<service>.v1`. A breaking change gets a new `v2` package served next to `v1` until every client has moved.
- **Never reuse or renumber a field.** Remove a field by marking its number `reserved`.
- **Enums start with `<ENUM>_UNSPECIFIED = 0`,** so an unset value is never mistaken for a real one.
- **Errors are gRPC status codes,** not fields: `INVALID_ARGUMENT` for bad input, `UNAVAILABLE` when a model or store failed (safe to retry), `FAILED_PRECONDITION` for missing configuration, `INTERNAL` for the rest. The `error-code` trailing metadata carries the service's own error code.
- **The request id travels in the `x-request-id` metadata.** ms-chatbot sends the interaction id.
- **Every call has a deadline,** set by the client (`timeout=`).

## Generate the code

The Dockerfiles generate it at build time; nothing generated is committed. Build an image from the repository root:

```bash
docker build --platform linux/arm64 -f ms-guardrail/Dockerfile -t ms-guardrail .
```

To generate it for an editor or the tests, from a service folder:

```bash
python -m grpc_tools.protoc -I ../protos \
  --python_out=generated --grpc_python_out=generated --pyi_out=generated \
  ../protos/rag/guardrail/v1/guardrail.proto
```

A proto that imports others is generated together with them: `rag/orchestrator/v1` needs `rag/routing/v1` and `rag/query_translator/v1` on the same command.

The code imports it as `from rag.guardrail.v1 import guardrail_pb2, guardrail_pb2_grpc` (`generated/` is on `PYTHONPATH`).

## Try a server

Reflection is on outside production, so [grpcurl](https://github.com/fullstorydev/grpcurl) needs no `.proto` file:

```bash
grpcurl -plaintext localhost:50051 list
grpcurl -plaintext -H 'x-request-id: it_123' \
  -d '{"interaction_id": "it_123", "text": "My card is 4111 1111 1111 1111"}' \
  localhost:50051 rag.guardrail.v1.GuardrailService/CheckInput
grpcurl -plaintext localhost:50051 grpc.health.v1.Health/Check
```
