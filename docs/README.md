# Architecture notes

How the ten services connect: who calls whom, over which protocol, what each one owns, and the contracts between them. The [root README](../README.md) explains the design. Each service README has its own contract and configuration.

## Transport

| Where | Protocol | Why |
|---|---|---|
| **Edge:** users and the admin UI | **REST + SSE** over HTTPS | Works in every browser and through every proxy. A chat answer streams back on the same request. |
| **Internal, ECS to ECS:** ms-chatbot → guardrail, query-translator, routing, validator | **gRPC** over ECS Service Connect | Typed contracts in [`protos/`](../protos), a deadline on every call, one long-lived HTTP/2 connection per service |
| **Internal, Lambda to ECS:** ms-ingestion `CheckContent` → ms-guardrail | **gRPC** through the internal ALB (HTTPS listener, gRPC target group) | Lambda cannot resolve Service Connect names |
| **Internal, to a Lambda:** ms-chatbot → ms-embedder; the workflow → every step | **Lambda invoke** with a JSON event (boto3, Step Functions) | No server to run, and the event is the contract |
| **Fan-out** | EventBridge `document.*` events | Listeners can be added without changing ingestion |

gRPC does not make an answer much faster, because the model calls take seconds and a REST hop inside the VPC takes milliseconds. What it gives is the rest: contracts that are checked at build time, deadlines that travel with the call, many calls multiplexed over one connection, and streaming if it is ever needed.

It also has costs:

- the code has to be generated from the `.proto` files;
- debugging takes `grpcurl` and reflection instead of `curl`;
- `protos/` is shared, so a change is coordinated across services.

## Service map

| Service | Runs on | Address | Called by |
|---|---|---|---|
| [ms-chatbot](../ms-chatbot) | ECS Fargate, internet-facing ALB | `https://<chat-host>/api/v1/chat` (REST + SSE) | Users (JWT) |
| [ms-guardrail](../ms-guardrail) | ECS Fargate | `guardrail:50051` (Service Connect); internal ALB for `ScanContent` | ms-chatbot, ms-ingestion |
| [ms-query-translator](../ms-query-translator) | ECS Fargate | `query-translator:50051` | ms-chatbot |
| [ms-routing](../ms-routing) | ECS Fargate | `routing:50051` | ms-chatbot |
| [ms-validator](../ms-validator) | ECS Fargate, plus a CI job and a scheduled task | `validator:50051` | ms-chatbot, CI |
| [ms-embedder](../ms-embedder) | Lambda (zip) | `${Stage}-ms-embedder` | ms-chatbot (queries), ingestion workflow (chunks) |
| [ms-ingestion](../ms-ingestion) | HTTP API + Lambda, Step Functions | `https://<api-host>/api/v1/uploads` (REST) | Admin UI (JWT), GuardDuty scan events |
| [ms-parser](../ms-parser) | Lambda (container image) | `${Stage}-ms-parser` | Ingestion workflow |
| [ms-ocr](../ms-ocr) | Lambda (zip) | `${Stage}-ms-ocr` | Ingestion workflow |
| [ms-chunking](../ms-chunking) | Lambda (zip) | `${Stage}-ms-chunking` | Ingestion workflow |

## Calls

### Serving: one chat request

| Step | Caller → callee | Call | Deadline | On failure |
|---|---|---|---|---|
| 1 | chatbot → guardrail | gRPC `CheckInput` | 5 s | Fail closed: `safety_check_unavailable` error event, no answer |
| 2 | chatbot → query-translator | gRPC `Translate` | 5 s | Retryable error event. Inside the translator, a model failure becomes one `unclear` query |
| 3 | chatbot → routing | gRPC `Route` | 5 s | Hand off. Inside routing, the last good policy is kept |
| 4 | chatbot → embedder | `lambda:invoke` `{"input_type": "search_query", "texts": [...]}` | SDK timeout | Retryable error event |
| 5 | chatbot → OpenSearch | BM25 + k-NN on alias `knowledge-live`, with the access filter inside both | | Retryable error event |
| 6 | chatbot → Bedrock | Cohere Rerank, then Claude (streamed) | `ANSWER_TIMEOUT_SECONDS` | Retryable error event. A model refusal retracts the answer |
| 7 | chatbot → guardrail, validator | gRPC `CheckOutput` and `CheckSentence` in parallel, then `Unmask`, per sentence | 5 s | Fail closed: the stream stops and the answer is retracted |
| 8 | chatbot → validator | gRPC `CheckAnswer` | 30 s | Fail closed: the answer is retracted and replaced with a not-enough-evidence message |

Every stream ends with a `done` event, whatever happened before it. gRPC clients retry `UNAVAILABLE` only, at most 3 attempts, inside the deadline. Every call carries the interaction id in the `x-request-id` metadata.

### Ingestion: one document version

The state machine is [`ms-ingestion/statemachine/ingestion.asl.json`](../ms-ingestion/statemachine/ingestion.asl.json). Each step reads its input from S3 and writes its output to S3. The states pass only locations and counts, because Step Functions payloads are limited to 256 KB.

```
raw file ─► ms-parser ─► parsed.json ─┐
        └─► ms-ocr ────► ocr.json ────┴─► normalize ─► canonical.json ─► CheckContent (gRPC ScanContent)
                                                                              │
              OpenSearch (staging) ◄─ index ◄─ embeddings.jsonl ◄─ ms-embedder ◄─ chunks.jsonl ◄─ ms-chunking
```

All artifacts of one version live under `s3://<derived>/<document_id>/<version>/`, where `version` is the SHA-256 of the file.

## Contracts

| Contract | Producer | Consumers |
|---|---|---|
| [gRPC services](../protos) (`rag.<service>.v1`) | ms-guardrail, ms-query-translator, ms-routing, ms-validator | ms-chatbot, ms-ingestion |
| [Canonical document](contracts/canonical-document.schema.json) | ms-ingestion (normalize step, from the ms-parser and ms-ocr output) | ms-chunking, ms-guardrail scan |
| [Chunk](contracts/chunk.schema.json) | ms-chunking | ms-embedder, ms-ingestion (index step) |
| [Index mapping](../ms-ingestion/src/infrastructures/search/index_mapping.json) | ms-ingestion | ms-chatbot (search) |
| REST models | ms-chatbot and ms-ingestion, `src/presenters/apis/models/` (OpenAPI at `/docs`) | The web app, the admin UI, ms-validator's evaluation run |
| Lambda events | Each Lambda service, `src/presenters/lambdas/models/` and the README's Contract section | ms-ingestion state machine, ms-chatbot |

A breaking change gets a new version, and both versions are served until every consumer has moved:

- a new `schema_version` for a JSON contract;
- a new `/api/v2` path for REST;
- a new `rag.<service>.v2` package for gRPC.

## Who owns what

Services never share a database. Each store has one owner, and only the owner writes to it.

| Store | Owner | Others |
|---|---|---|
| S3 buckets: landing, quarantine, raw, derived | ms-ingestion | The Lambda steps read and write `derived` |
| OpenSearch index and the aliases `knowledge-write`, `knowledge-live` | ms-ingestion | ms-chatbot reads `knowledge-live` only |
| DocumentDB `ingestion` (uploads, versions) | ms-ingestion | |
| DocumentDB `chatbot` (interactions, events, answer cache) | ms-chatbot | |
| DocumentDB `guardrail` (PII tokens, with a TTL) | ms-guardrail | |
| DynamoDB embedding cache | ms-embedder | |
| AppConfig routing policy | ms-routing | |
| SQS review queue, golden set | ms-validator | |
| EventBridge bus `rag-${Stage}` | ms-ingestion publishes `document.*` | ms-chatbot (cache), alarms |

## Conventions in every service

Every service has the same layered layout:

```
server.py | handler.py       entry point: uvicorn (REST), the gRPC server, or the Lambda handler
src/
├── configs/settings.py      pydantic-settings Settings from environment variables, get_settings() cached
├── domains/                 entities and rules: dataclasses and enums, no I/O
├── applications/
│   ├── dtos/                frozen dataclasses in and out of the use cases
│   ├── ports/               typing.Protocol interfaces to the outside world
│   ├── use_cases/           one class per use case, with an execute() method
│   └── errors.py            ApplicationError(message, detail, cause) and its subclasses
├── infrastructures/<kind>/  adapters that implement the ports: Bedrock, S3, DocumentDB, OpenSearch, gRPC clients
└── presenters/              apis/ (FastAPI), grpc/ (servicers) or lambdas/ (handlers)
tests/                       api/ | grpc/ | lambdas/, and unit/ mirroring src/
```

- **Dependencies point inward.** `presenters` → `applications` → `domains`. `infrastructures` implements the ports, and only the presenters' dependency module picks the adapters.
- **Adapters are built once per process.** That is the FastAPI lifespan, the gRPC `ServerState`, or an `lru_cache` that lives as long as the Lambda container.
- **Errors map once, at the edge:**

  | Error | HTTP | gRPC |
  |---|---|---|
  | `InvalidInputError` | 400 | `INVALID_ARGUMENT` |
  | `NotFoundError` | 404 | `NOT_FOUND` |
  | `DependencyUnavailableError` | 503 | `UNAVAILABLE` |
  | `ModelProviderError` | 502 | `UNAVAILABLE` |
  | `ProviderConfigurationError` | 500 | `FAILED_PRECONDITION` |

  Lambda handlers re-raise, so Step Functions can match the class name. Use cases wrap unknown exceptions in their own error (`raise XError(...) from exc`).
- **Request id.** It arrives as the `x-request-id` header or metadata, or a new one is created. It is logged and sent on every outgoing call.
- **Tests.** Each test file names the behaviour to cover. The tests are skipped until the code exists.
- **Claude on Bedrock.**
  - Clients: `anthropic[bedrock]`'s `AsyncAnthropicBedrockMantle`, or `AnthropicBedrockMantle` in the sync Lambda services.
  - Settings: effort is set per service, and structured output uses strict tools with `tool_choice: auto`.
  - A `refusal` stop reason is handled explicitly.

## To verify before implementing

These are marked `TODO` in the code. They are the places most likely to be wrong in a template.

- **Anthropic SDK:** the Bedrock Mantle clients in `anthropic[bedrock]==0.125.0` (import path, arguments), and the IAM resource ARN format for `bedrock-mantle:CreateInference`. The templates use `Resource: "*"` for now.
- **Cohere on Bedrock:** the request and response bodies of Cohere Embed v4 (text, image and mixed inputs) and of Cohere Rerank 3.5.
- **Async database clients:** pymongo's `AsyncMongoClient` with DocumentDB, and `opensearch-py`'s `AsyncOpenSearch` with SigV4 signing.
- **gRPC through the ALB:**
  - the target group (`Protocol: HTTP`, `ProtocolVersion: GRPC`) reaching a plaintext server on port 50051;
  - the health check on `/grpc.health.v1.Health/Check`;
  - the client's `retryPolicy` service config.
- **Ingestion edge:**
  - Mangum with `lifespan="off"` on the HTTP API `$default` stage;
  - how the HTTP API JWT authorizer passes array claims (roles) to the function;
  - the field names in the GuardDuty Malware Protection for S3 scan-result event, and the role policy for the protection plan.
- **Parser and OCR images:**
  - the `pypdfium2` 5.x render API;
  - LibreOffice in the ms-parser container image (version, download source, shared libraries).
- **Refusals:** a client-side fallback when Claude refuses (server-side fallbacks are not offered on Bedrock).

Not templated yet:

- the scheduled refresh job;
- the ms-chatbot consumer that clears cached answers on `document.live`;
- the one-off script that creates the index and its aliases;
- the shared infrastructure stack: VPC and endpoints, ECS cluster, Service Connect namespace, the two ALBs, DocumentDB, the OpenSearch domain.
