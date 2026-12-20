# Architecture notes

How the thirteen services connect: who calls whom, over which protocol, what each one owns, and the contracts between them. The [root README](../README.md) explains the design. Each service README has its own contract and configuration.

## Transport

| Where | Protocol | Why |
|---|---|---|
| **Edge:** users and the admin UI | **REST + SSE** over HTTPS | Works in every browser and through every proxy. A chat answer streams back on the same request. |
| **Edge:** agents in other projects → ms-retriever, ms-site-interaction-mcp | **MCP** (streamable HTTP) with OAuth bearer tokens | Any MCP client can search the knowledge base with the same access rules, without going through the chatbot |
| **Internal, ECS to ECS:** ms-chatbot → guardrail, query-translator, routing or orchestrator, retriever, validator; ms-orchestrator → retriever | **gRPC** over ECS Service Connect | Typed contracts in [`protos/`](../protos), a deadline on every call, one long-lived HTTP/2 connection per service |
| **Internal, Lambda to ECS:** ms-ingestion `CheckContent` → ms-guardrail | **gRPC** through the internal ALB (HTTPS listener, gRPC target group) | Lambda cannot resolve Service Connect names |
| **Internal, to a Lambda:** ms-retriever → ms-embedder; the workflow → every step | **Lambda invoke** with a JSON event (boto3, Step Functions) | No server to run, and the event is the contract |
| **To the browser:** ms-site-interaction-mcp → AgentCore Browser | **CDP** over a SigV4-signed WebSocket (Playwright `connect_over_cdp`) | No browser runs in the service's tasks; each session is an isolated managed browser in its own VPC |
| **Fan-out** | EventBridge `document.*` events | Listeners can be added without changing ingestion |
| **To the case system** | EventBridge `HandoffRequested` events | The case system is outside this repository; ms-chatbot only publishes |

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
| [ms-routing](../ms-routing) | ECS Fargate | `routing:50051` | ms-chatbot (split mode) |
| [ms-orchestrator](../ms-orchestrator) | ECS Fargate | `orchestrator:50051` | ms-chatbot (orchestrator mode) |
| [ms-retriever](../ms-retriever) | ECS Fargate: a gRPC service and an MCP service, one image | `retriever:50051`; `https://<mcp-host>/mcp` (MCP) | ms-chatbot, ms-orchestrator (coverage lookups); agents (OAuth) |
| [ms-validator](../ms-validator) | ECS Fargate, plus a CI job and a scheduled task | `validator:50051` | ms-chatbot, CI |
| [ms-site-interaction-mcp](../ms-site-interaction-mcp) | ECS Fargate behind its own ALB; browsers in AgentCore Browser | `https://<browser-mcp-host>/mcp` (MCP) | Agents (OAuth) |
| [ms-embedder](../ms-embedder) | Lambda (zip) | `<stage>-ms-embedder` | ms-retriever (queries), ingestion workflow (chunks) |
| [ms-ingestion](../ms-ingestion) | HTTP API + Lambda, Step Functions | `https://<api-host>/api/v1/uploads` (REST) | Admin UI (JWT), GuardDuty scan events |
| [ms-parser](../ms-parser) | Lambda (container image) | `<stage>-ms-parser` | Ingestion workflow |
| [ms-ocr](../ms-ocr) | Lambda (zip) | `<stage>-ms-ocr` | Ingestion workflow |
| [ms-chunking](../ms-chunking) | Lambda (zip) | `<stage>-ms-chunking` | Ingestion workflow |

## Calls

### Serving: one chat request

| Step | Caller → callee | Call | Deadline | On failure |
|---|---|---|---|---|
| 1 | chatbot → guardrail | gRPC `CheckInput` | 5 s | Fail closed: `safety_check_unavailable` error event, no answer |
| 2 | chatbot → query-translator | gRPC `Translate` | 5 s | Retryable error event. Inside the translator, a model failure becomes one `unclear` query for routing's reasoning tier |
| 3 | chatbot → retriever | gRPC `Retrieve` for each knowledge question without an FAQ match, started at once | 10 s | Dropped: the search runs again if routing asks for it |
| 4 | chatbot → routing | gRPC `Route` | 12 s, above routing's own 8 s reasoning timeout | Fail closed: the turn goes to a person. Inside routing, a failed reasoning call leaves tier 1's decision, marked degraded |
| 5 | chatbot → retriever | gRPC `Retrieve` with routing's search queries (or the result of step 3), or `GetFaqAnswer` | 10 s | Retryable error event. An FAQ entry that is gone falls back to a search |
| 5a | retriever → embedder, OpenSearch, Bedrock | `lambda:invoke` `{"input_type": "search_query", ...}`, then BM25 + k-NN on alias `knowledge-live` with the access filter inside both, then Cohere Rerank | inside the 10 s | `UNAVAILABLE` to ms-chatbot |
| 6 | chatbot → Bedrock | Claude (streamed) | `ANSWER_TIMEOUT_SECONDS` | Retryable error event. A model refusal retracts the answer |
| 7 | chatbot → guardrail, validator | gRPC `CheckOutput` and `CheckSentence` in parallel, then `Unmask`, per sentence | 5 s | Fail closed: the stream stops and the answer is retracted |
| 8 | chatbot → validator | gRPC `CheckAnswer` | 30 s | Fail closed: the answer is retracted and replaced with a not-enough-evidence message |
| 2–4 | chatbot → orchestrator, in orchestrator mode instead of steps 2 to 4 | gRPC `PlanTurn` | 30 s, above the orchestrator's own 25 s deadline for its tool loop (10 s with the single strategy) | Fail closed: the turn goes to a person. Inside the orchestrator, a failed or refused planner hands the whole turn off, marked degraded. No speculative search in this mode |
| 2–4a | orchestrator → retriever, agent strategy only | gRPC `Retrieve` with the model's draft search queries and `top_n` 5; only coverage and titles reach the model | 3 s per lookup, at most 4 lookups, inside the 25 s | The lookup goes back to the model as an error result and it plans without it |
| 9 | chatbot → EventBridge | `PutEvents` `HandoffRequested`, at most one per turn | SDK timeout | Retryable error event: a handoff is never reported as done when it was not published |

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
| [gRPC services](../protos) (`rag.<service>.v1`) | ms-guardrail, ms-query-translator, ms-routing, ms-orchestrator, ms-retriever, ms-validator | ms-chatbot, ms-ingestion; ms-orchestrator (`Retrieve`) |
| MCP tools `search_knowledge`, `get_faq_answer` | ms-retriever, [`src/presenters/mcp/`](../ms-retriever/src/presenters/mcp) | Agents in other projects |
| MCP tools `browser_*` | ms-site-interaction-mcp, [`src/presenters/mcp/tools/`](../ms-site-interaction-mcp/src/presenters/mcp/tools) | Agents in other projects |
| [Scope, FAQ, policy, site list](../config) | `config/`, changed by pull request | ms-query-translator, ms-routing, ms-orchestrator, ms-retriever, ms-site-interaction-mcp |
| `HandoffRequested` event | ms-chatbot, [`src/infrastructures/cases/`](../ms-chatbot/src/infrastructures/cases) | The case system |
| [Canonical document](contracts/canonical-document.schema.json) | ms-ingestion (normalize step, from the ms-parser and ms-ocr output) | ms-chunking, ms-guardrail scan |
| [Chunk](contracts/chunk.schema.json) | ms-chunking | ms-embedder, ms-ingestion (index step) |
| [Index mapping](../ms-ingestion/src/infrastructures/search/index_mapping.json) | ms-ingestion | ms-retriever (search) |
| REST models | ms-chatbot and ms-ingestion, `src/presenters/apis/models/` (OpenAPI at `/docs`) | The web app, the admin UI, ms-validator's evaluation run |
| Lambda events | Each Lambda service, `src/presenters/lambdas/models/` and the README's Contract section | ms-ingestion state machine, ms-retriever |

A breaking change gets a new version, and both versions are served until every consumer has moved:

- a new `schema_version` for a JSON contract;
- a new `/api/v2` path for REST;
- a new `rag.<service>.v2` package for gRPC.

## Who owns what

Services never share a database. Each store has one owner, and only the owner writes to it.

| Store | Owner | Others |
|---|---|---|
| S3 buckets: landing, quarantine, raw, derived | ms-ingestion | The Lambda steps read and write `derived` |
| OpenSearch index and the aliases `knowledge-write`, `knowledge-live` | ms-ingestion | ms-retriever reads `knowledge-live` only |
| DocumentDB `ingestion` (uploads, versions) | ms-ingestion | |
| DocumentDB `chatbot` (interactions, events, conversation state, answer cache) | ms-chatbot | |
| DocumentDB `guardrail` (PII tokens, with a TTL) | ms-guardrail | |
| DynamoDB embedding cache | ms-embedder | |
| AppConfig routing policy (`routing-policy`), from `config/policy.yaml` | `config/` | ms-routing and ms-orchestrator read it |
| AppConfig assistant scope (`assistant-scope`), from `config/scope.yaml` | `config/` | ms-query-translator, ms-routing and ms-orchestrator read it |
| AppConfig site list (`browser-sites`), from `config/sites.yaml` | `config/` | ms-site-interaction-mcp reads it; the browser's DNS allowlist is built from the file at deploy |
| AppConfig feature flags (`feature-flags`), starting values from `config/feature-flags.json` | `config/` (starting values), AppConfig (live values) | ms-orchestrator reads `orchestrator_agent_planner` on every turn to pick its planner; switched in AppConfig without a deploy |
| FAQ, `config/faq.yaml` for now, a database later | `config/` | ms-retriever serves the answers; ms-query-translator and ms-orchestrator read the questions only |
| DynamoDB browser sessions (owner, handle, TTL) | ms-site-interaction-mcp | |
| SQS review queue, golden set | ms-validator | |
| EventBridge bus `rag-<stage>` | ms-ingestion publishes `document.*` | ms-chatbot (cache), alarms |
| EventBridge bus `rag-<stage>-cases` | ms-chatbot publishes `HandoffRequested` | The case system |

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
└── presenters/              apis/ (FastAPI), grpc/ (servicers), mcp/ or lambdas/ (handlers)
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

- **Anthropic SDK:** the Bedrock Mantle clients in `anthropic[bedrock]==0.125.0` (import path, arguments), and the IAM resource ARN format for `bedrock-mantle:CreateInference`. The CDK stacks use `Resource: "*"` for now.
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
- **MCP:** the streamable HTTP transport and the OAuth resource-server settings of the `mcp` SDK behind an ALB.
- **Browser MCP:**
  - the approval round trip needs MCP clients on protocol version 2026-07-28 or later; older clients are told to let the user act;
  - the AgentCore `BrowserClient` session calls in `bedrock-agentcore==1.30.0`;
  - the names the managed browser itself resolves in VPC mode, and the format of its enterprise policy file.
- **CDK:** the Lambda bundling commands (they need Docker), and the role policy of the GuardDuty protection plan.

Not templated yet:

- the scheduled refresh job;
- the ms-chatbot consumer that clears cached answers on `document.live`;
- the one-off script that creates the index and its aliases;
- DocumentDB and the OpenSearch domain: the CDK app takes their addresses as context values ([`infra/`](../infra/README.md));
- in `rag-platform`: WAF on the public load balancer, VPC interface endpoints, and the private DNS record of the guardrail scan listener.
