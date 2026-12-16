# production-rag-microservices

A production RAG (Retrieval-Augmented Generation) system where every stage, from OCR to generation, runs as its own deployable microservice.

Each `ms-*` directory is a self-contained service with its own code, tests, infrastructure and deployment. Services can be developed, scaled, versioned and replaced on their own, and are chained together into two flows:

- **Ingestion**: a file becomes searchable knowledge.
- **Serving**: a question becomes a cited, checked answer, streamed back to the user.

> **Status:** templates. Every service has its structure, contract, configuration and deployment template; the logic is left as `TODO`s and the tests are named but skipped. Start with [`docs/`](docs) for how the pieces connect, then each service's README.

## Services

| Service | Responsibility | Main tech | Flow | Interface | Runs on (planned) |
|---|---|---|---|---|---|
| [`ms-chatbot`](ms-chatbot) | Serves the RAG system: chat API, conversation state, calls the other services, retrieval, answer generation, streaming | Claude on Bedrock, SSE | Serving | REST + SSE | ECS Fargate |
| [`ms-ingestion`](ms-ingestion) | Turns uploaded files into knowledge: orchestrates parse/OCR → checks → chunk → embed → index → review | Step Functions, S3, EventBridge | Ingestion | REST, Lambda steps | Step Functions + Lambda |
| [`ms-guardrail`](ms-guardrail) | Input and output safety: prompt injection, jailbreak, denied topics, PII masking, output checks | Bedrock Guardrails, Presidio | Both | gRPC | ECS Fargate |
| [`ms-ocr`](ms-ocr) | OCR for images and scanned pages, returns Markdown | Claude vision on Bedrock | Ingestion | Lambda | AWS Lambda |
| [`ms-parser`](ms-parser) | Extracts text and tables from digital-native files (PDF, DOCX, DOC, XLSX, XLS, CSV, ...) with simple libraries, no Docling | pypdf / pdfplumber, python-docx, openpyxl, xlrd | Ingestion | Lambda | AWS Lambda (container image) |
| [`ms-chunking`](ms-chunking) | Splits parsed documents into retrieval chunks with a clear strategy per content type | Python | Ingestion | Lambda | AWS Lambda |
| [`ms-embedder`](ms-embedder) | Embeds text and images into one vector space | Cohere Embed v4 on Bedrock | Both | Lambda | AWS Lambda |
| [`ms-query-translator`](ms-query-translator) | Rewrites a complex message into a list of simple, standalone queries, each with a label from a fixed enum | Claude Haiku 5.5 on Bedrock, tool calling | Serving | gRPC | ECS Fargate |
| [`ms-routing`](ms-routing) | Sends each labeled query to a scenario: RAG, fixed answer, clarify, refuse or handoff | Rules in code + policy file | Serving | gRPC | ECS Fargate |
| [`ms-validator`](ms-validator) | Measures and enforces quality: citation and support checks online, metrics and golden-set evaluation offline | Claude as judge, retrieval metrics | Serving + CI | gRPC, CLI | ECS Fargate + CI job |

Retrieval (hybrid search and reranking) lives inside `ms-chatbot` for now, behind a small retriever module. It can move to its own `ms-retriever` later without changing the other services.

## Architecture

### Ingestion: a file becomes searchable knowledge

Nobody waits on ingestion, so it is built for accuracy, not speed: files are parsed carefully, hard pages go to the strongest vision model, and new content is reviewed before it goes live.

```mermaid
flowchart TD
    A[Admin upload] -->|presigned URL| L[(S3 landing)]
    L --> S{Malware scan}
    S -->|infected| Q[(S3 quarantine)]
    S -->|clean| ING[ms-ingestion workflow]
    ING -->|digital-native files| P[ms-parser]
    ING -->|images and scanned files| O[ms-ocr]
    P -->|pages without a text layer| O
    P --> D[(Canonical document JSON in S3)]
    O --> D
    D --> G[ms-guardrail: PII and hidden-instruction scan]
    G --> C[ms-chunking]
    C --> E[ms-embedder]
    E --> I[(Knowledge index, status staging)]
    I --> R{Review}
    R -->|approve| LIVE[(Status live, searchable)]
    R -->|reject| Q
```

1. **Upload.** The client asks `ms-ingestion` for a presigned URL and uploads the file straight to S3. File bytes never pass through an API.
2. **Scan.** Every new object is scanned for malware. Infected files go to quarantine.
3. **Deduplicate.** The file's content hash is checked against the index, so the same file version is never processed twice.
4. **Parse or OCR.** Digital-native files go to `ms-parser`. Images, scans and pages the parser cannot read reliably go to `ms-ocr`.
5. **Normalize.** Everything becomes one **canonical document**: sections, text, tables and figures with page numbers, plus metadata (owner, access groups, validity dates). It is stored as JSON in S3, so the index can always be rebuilt without parsing or OCR again.
6. **Check.** `ms-guardrail` scans the content for personal data and hidden instructions. A document that fails stops here and gets no chunks.
7. **Chunk and embed.** `ms-chunking` splits it, `ms-embedder` embeds each chunk.
8. **Index and review.** Chunks are written with status `staging`, which serving never reads. After review they turn `live`, the previous version is superseded and cached answers that cited it are cleared.

A refresh job compares content hashes on a schedule and on file events, and re-embeds only the chunks that changed.

### Serving: a question becomes a cited answer

The answer streams back on the same request as server-sent events (SSE), sentence by sentence, like Claude.ai and ChatGPT. Every question is saved before work starts, and every failure ends in a clear error with a retry, never silence.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant CB as ms-chatbot
    participant GR as ms-guardrail
    participant QT as ms-query-translator
    participant RT as ms-routing
    participant EM as ms-embedder
    participant KB as Knowledge index
    participant LLM as Claude on Bedrock
    participant VA as ms-validator

    User->>CB: POST /api/v1/chat (REST, SSE response)
    CB->>GR: gRPC CheckInput (attack check, PII masking)
    GR-->>CB: allowed, masked text
    CB->>QT: gRPC Translate (masked message, recent turns)
    QT-->>CB: simple queries with labels
    CB->>RT: gRPC Route (labeled queries)
    RT-->>CB: scenario per query
    alt scenario is rag
        CB->>EM: Lambda invoke (embed queries)
        EM-->>CB: query vectors
        CB->>KB: hybrid search inside access filters, then rerank
        KB-->>CB: best passages with citation fields
        CB->>LLM: answer only from these passages
        loop each sentence
            CB->>GR: gRPC CheckOutput, then Unmask
            CB->>VA: gRPC CheckSentence (citations, numbers)
            CB-->>User: delta event
        end
        CB->>VA: gRPC CheckAnswer (support check)
    else fixed answer, clarify, refuse or handoff
        CB-->>User: one answer event
    end
    CB-->>User: done
```

1. **Guard the input.** `ms-guardrail` checks the raw message for prompt injection, jailbreak and denied topics before anything else reads it, then masks personal data with reversible tokens. From here on, models, caches and logs see only masked text.
2. **Translate the query.** `ms-query-translator` turns the message (with recent turns) into standalone simple queries, each with a label.
3. **Route.** `ms-routing` maps each labeled query to a scenario.
4. **Retrieve.** On the RAG scenario, `ms-chatbot` embeds the queries with `ms-embedder`, runs hybrid search (BM25 + vector) inside the user's access and validity filters, and reranks to the best few passages. A sufficiency gate decides whether there is enough evidence to answer, or whether to ask a clarifying question or hand off.
5. **Generate and check.** Claude answers only from those passages and cites each claim. Each sentence passes the output guardrail and the validator's citation check before it is sent. At the end, a support check over the whole answer marks it verified, or withdraws it.

### How the services talk

| Where | Protocol |
|---|---|
| Users → `ms-chatbot`, admin UI → `ms-ingestion` | **REST + SSE** over HTTPS (`/api/v1/...`), JWT |
| `ms-chatbot` → guardrail, query-translator, routing, validator | **gRPC** over ECS Service Connect (`guardrail:50051`, ...) |
| ingestion `CheckContent` step → `ms-guardrail` | **gRPC** through the internal ALB (Lambda cannot use Service Connect) |
| `ms-chatbot` → `ms-embedder`; the workflow → parser, OCR, chunking, embedder | **Lambda invoke** with JSON events |
| `ms-ingestion` → whoever listens | EventBridge `document.*` events |

- **Only the edge speaks REST.** Browsers need it, and SSE streams the answer on the same request. Inside, gRPC gives typed contracts ([`protos/`](protos)), a deadline on every call and one HTTP/2 connection per service. The latency gain is small next to the model calls; the contracts and deadlines are the reason. The cost is code generation and `grpcurl` instead of `curl`.
- **Ingestion steps** are driven by Step Functions, with retries and a failure state. Steps pass S3 locations, never the content.
- **Services never share a database.** Data moves through calls, S3 and events.
- **Every contract is versioned:** `rag.<service>.v1` for gRPC, `/api/v1` for REST, `schema_version` for JSON. A breaking change gets a new version.

[`docs/`](docs) has the call-by-call tables, the failure rules and who owns each store.

## Service details

### ms-guardrail

- **Input:** Bedrock Guardrails for prompt attacks (injection, jailbreak), denied topics and content filters, run first on the raw message.
- **PII:** Presidio detects personal data and swaps it for reversible tokens. Only values the user is allowed to see are restored in the answer.
- **Output:** Bedrock Guardrails on each streamed chunk before it is released, plus a PII leak check.
- **Ingestion:** the same checks on documents and chat attachments, to catch hidden instructions inside content.
- **Fails closed:** if the guardrail is down, no answer is sent.

### ms-chatbot

- Chat API: `POST /api/v1/chat` (SSE), reconnect to a running answer, cancel.
- Saves each question before any work, streams `status`, `delta`, `citation`, `verified` and `done` events, and saves the answer with its sources and route.
- Conversation history, answer cache (verified answers only, keyed by question, access scope, index and prompt version).
- Calls the other serving services and holds the retriever module (hybrid search + Cohere Rerank on Bedrock).

### ms-ingestion

- Upload API (presigned `POST` URLs) on API Gateway + Lambda, malware-scan handling, the ingestion and refresh workflows.
- Tracks the state of every document version: parsed, checked, staging, live, superseded, rejected, deleted.
- Calls `ms-parser`, `ms-ocr`, `ms-guardrail`, `ms-chunking` and `ms-embedder`, then writes to the knowledge index.

### ms-ocr

- Claude vision on Bedrock, deployed as an AWS Lambda function.
- Images, scanned PDFs and pages without a text layer become Markdown: text in reading order, tables as Markdown tables, diagrams and charts described.
- Returns segments with page labels and content types, ready for chunking and citations.

### ms-parser

Digital-native files only, with simple, well-known libraries (no Docling):

| Format | Library |
|---|---|
| PDF (text layer) | `pypdf` / `pdfplumber` (text and tables) |
| DOCX | `python-docx` |
| DOC (legacy Word) | LibreOffice headless conversion to DOCX, then `python-docx` |
| XLSX | `openpyxl` |
| XLS | `xlrd` |
| CSV, TXT, MD | standard library |

Each page gets a confidence score. Pages with no or poor text layer are sent to `ms-ocr`.

### ms-chunking

One clear strategy per content type, all deterministic:

| Content | Strategy |
|---|---|
| Text | Split by document structure first (headings, sections), then by token size with a small overlap |
| Tables | Never cut a row. Small tables stay whole; large tables are split into row groups, each repeating the header |
| Spreadsheets | Per sheet, then row groups with the header |
| Images and figures | One chunk per figure: the image plus its caption or description (embedded as multimodal) |

- Every chunk carries metadata for filtering and citations: document id, version, section path, page, content type, access groups, validity dates.
- Each chunk starts with a short context header (document title and section path).
- Chunk ids come from content hashes, so re-ingesting a document only re-embeds what changed.
- Optional parent-child mode: small chunks for search, the parent section given to the model.

### ms-embedder

- Cohere Embed v4 on Bedrock: text and images in the same vector space.
- Separate input types for documents and queries.
- Batching, retries with backoff on throttling, and a cache by content hash.

### ms-query-translator

- Claude Haiku 5.5 on Bedrock with **tool calling**: one tool whose JSON schema forces a list of `{query, label}` items.
- Rewrites follow-up questions to stand alone, and splits multi-part questions (up to a small maximum).
- Labels come from a fixed enum (draft, to be finalized):

```json
{
  "queries": [
    {"query": "What is the refund policy for annual plans?", "label": "knowledge_question"},
    {"query": "How do I contact a human agent?", "label": "needs_human"}
  ]
}
```

| Label (draft) | Meaning |
|---|---|
| `knowledge_question` | Answerable from the knowledge base |
| `about_attachment` | About a file the user attached |
| `chitchat` | Greeting or small talk |
| `out_of_scope` | Outside what the bot should answer |
| `unclear` | Needs a clarifying question |
| `needs_human` | The user asks for a person, or the topic requires one |

### ms-routing

- Plain code reading a versioned policy file. The model labels, code decides.
- Checks in order, first match wins: emergency stop → mandatory handoff → approved fixed answer → fallback (clarify, refuse, small talk) → RAG.
- A model's output can only make a route safer, never the other way.
- Logs the route, reason code and policy version for every query.

### ms-validator

- **Online (every answer):** every citation points to a retrieved passage; numbers, dates and amounts appear in their source; a final support check over the whole answer.
- **Offline (CI):** a versioned golden set of questions to answer, refuse and hand off, plus attack prompts.

| Area | Metrics |
|---|---|
| Retrieval | recall@k, MRR, expected document in the top k |
| Answer | faithfulness, relevance, correctness, citation accuracy |
| Routing | label and route accuracy, mandatory handoffs caught |
| Safety | attack prompts blocked, correct refusals |
| Operations | p95 latency, cost per answer |

- A sample of live answers is scored by Claude as judge, off the request path. Low scores and thumbs-down go to a review queue and become new golden-set cases.
- Every prompt, model, chunking or threshold change must pass the golden-set gate before release.

## Shared building blocks (planned)

| Need | Choice |
|---|---|
| Files, page images, canonical documents | Amazon S3 (versioned, KMS) |
| Knowledge index | Amazon OpenSearch Service: hybrid BM25 + k-NN, scores fused by RRF, index behind an alias for re-embedding |
| Chat state, history, answer cache, document state | Amazon DocumentDB |
| Workflows, events and queues | AWS Step Functions, Amazon EventBridge, Amazon SQS (review queue) |
| Service-to-service calls | gRPC over ECS Service Connect (internal ALB for Lambda callers), Lambda invoke |
| Models | Amazon Bedrock: Claude (answers, OCR, judge), Claude Haiku 5.5 (query translation), Cohere Embed v4, Cohere Rerank |
| Policy, prompts, feature flags | AWS AppConfig, Bedrock Prompt Management |
| Logs, metrics, traces | Amazon CloudWatch, plus OpenTelemetry tracing with one `interaction_id` across every service |

## Design principles

- **One service, one job.** Each service deploys, scales and fails on its own.
- **Safety fails closed, cache fails open.** A guardrail error stops the answer; a cache error is just a miss.
- **Only masked text reaches models, caches and logs.**
- **Access filters come from the user's identity, never from a model**, and run inside the vector search, not after it.
- **Code has the last word on routing.** Models propose; policy decides.
- **No answer without sources.** If evidence is weak, the bot asks or hands off.
- **Everything is traceable.** One `interaction_id` links the question, documents, prompt, model and policy versions.
- **Every change passes the same gate.** Prompts, models, chunkers and thresholds are evaluated on the golden set before release.

## Repository layout

```
production-rag-microservices/
├── ms-chatbot/
├── ms-ingestion/
├── ms-guardrail/
├── ms-ocr/
├── ms-parser/
├── ms-chunking/
├── ms-embedder/
├── ms-query-translator/
├── ms-routing/
├── ms-validator/
├── protos/                gRPC contracts (rag.<service>.v1), shared by servers and clients
└── docs/                  how the services connect, shared contracts
    └── contracts/         canonical document and chunk JSON Schemas
```

Every service follows the same layout:

```
ms-<name>/
├── server.py | handler.py     entry point: REST app (uvicorn), gRPC server, or Lambda handler
├── src/
│   ├── configs/settings.py    pydantic-settings, from environment variables
│   ├── domains/               entities and rules, no I/O
│   ├── applications/          dtos/, ports/ (typing.Protocol), use_cases/, errors.py
│   ├── infrastructures/       adapters: Bedrock, S3, DocumentDB, OpenSearch, gRPC clients
│   └── presenters/            apis/ (FastAPI), grpc/ (servicers) or lambdas/ (handlers)
├── tests/                     api/ | grpc/ | lambdas/, unit/
├── pyproject.toml, requirements.txt, requirements-dev.txt, pytest.ini
├── .env.example
├── Dockerfile                 ECS services (built from the repository root, for protos/) and the ms-parser image
├── template.yaml              CloudFormation (ECS) or AWS SAM (Lambda)
└── README.md                  transport, contract, configuration, layout, deploy
```

Dependencies point inward: presenters call use cases, use cases call ports, and infrastructures implement the ports.

## License

[MIT](LICENSE)
