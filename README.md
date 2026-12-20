# production-rag-microservices

A production RAG (Retrieval-Augmented Generation) system where every stage, from OCR to generation, runs as its own deployable microservice.

Each `ms-*` directory is a self-contained service with its own code, tests, image and settings. One AWS CDK app under [`infra/`](infra) deploys them, with one stack per service. Services can be developed, scaled, versioned and replaced on their own, and are chained together into two flows:

- **Ingestion**: a file becomes searchable knowledge.
- **Serving**: answers a user's question with sources and checks, streaming it back as it is written.

> **Status:** templates. Every service has its structure, contract, configuration and a CDK stack; the logic is left as `TODO`s and the tests are named but skipped. Start with [`docs/`](docs) for how the pieces connect, then each service's README.

## Services

| Service | Responsibility | Main tech | Flow | Interface | Runs on (planned) |
|---|---|---|---|---|---|
| [`ms-chatbot`](ms-chatbot) | Serves the RAG system: chat API, conversation state, calls the other services, answer generation, streaming, handoff requests | Claude on Bedrock, SSE | Serving | REST + SSE | ECS Fargate |
| [`ms-ingestion`](ms-ingestion) | Turns uploaded files into knowledge: orchestrates parse/OCR → checks → chunk → embed → index → review | Step Functions, S3, EventBridge | Ingestion | REST, Lambda steps | Step Functions + Lambda |
| [`ms-guardrail`](ms-guardrail) | Input and output safety: prompt injection, jailbreak, denied topics, PII masking, output checks | Bedrock Guardrails, Presidio | Both | gRPC | ECS Fargate |
| [`ms-ocr`](ms-ocr) | OCR for images and scanned pages, returns Markdown | Claude vision on Bedrock | Ingestion | Lambda | AWS Lambda |
| [`ms-parser`](ms-parser) | Extracts text and tables from digital-native files (PDF, DOCX, DOC, XLSX, XLS, CSV, ...) with simple libraries, no Docling | pypdf / pdfplumber, python-docx, openpyxl, xlrd | Ingestion | Lambda | AWS Lambda (container image) |
| [`ms-chunking`](ms-chunking) | Splits parsed documents into retrieval chunks with a clear strategy per content type | Python | Ingestion | Lambda | AWS Lambda |
| [`ms-embedder`](ms-embedder) | Embeds text and images into one vector space | Cohere Embed v4 on Bedrock | Both | Lambda | AWS Lambda |
| [`ms-query-translator`](ms-query-translator) | Rewrites a complex message into simple, standalone queries, each with a label, a topic and the FAQ entry that answers it, if any | Claude Haiku 5.5 on Bedrock, one strict tool | Serving | gRPC | ECS Fargate |
| [`ms-routing`](ms-routing) | Decides the action for each query (search, FAQ answer, clarify, chitchat, refuse, handoff) and returns it as labels | Rules in code, then Claude Haiku 5.5 for the queries they flag | Serving | gRPC | ECS Fargate |
| [`ms-orchestrator`](ms-orchestrator) | Translation and routing in one step: a complex message in, the simple questions and an action for each out, by the same policy as ms-routing | Claude Sonnet 5.5 on Bedrock in a short tool loop that can check coverage in ms-retriever (or one Claude Haiku 5.5 call), then the policy's rules in code | Serving | gRPC | ECS Fargate |
| [`ms-retriever`](ms-retriever) | Finds the evidence: hybrid search inside the user's access filters, rerank, coverage per query; serves the approved FAQ answers | OpenSearch, Cohere Rerank on Bedrock | Serving | gRPC, MCP | ECS Fargate |
| [`ms-validator`](ms-validator) | Measures and enforces quality: citation and support checks online, metrics and golden-set evaluation offline | Claude as judge, retrieval metrics | Serving + CI | gRPC, CLI | ECS Fargate + CI job |
| [`ms-site-interaction-mcp`](ms-site-interaction-mcp) | Browser tools for agents (open, read, click, type, fill forms) on a fixed list of websites, with approval for sensitive steps | FastMCP, Playwright, Amazon Bedrock AgentCore Browser | Agent tools | MCP | ECS Fargate + AgentCore Browser |

Retrieval is its own service, so other projects can use the same search and the same access rules: ms-chatbot calls `ms-retriever` over gRPC, and agents call it over MCP. Agents can also use a browser through `ms-site-interaction-mcp`. [`config/`](config) holds the assistant's scope, the FAQ, the routing policy and the browser's site list, each shared by the services that need it.

## Architecture

### Ingestion: a file becomes searchable knowledge

No user is waiting on ingestion, so it favours accuracy over speed: files are parsed carefully, hard pages go to the strongest vision model, and new content is reviewed before it goes live.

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
5. **Normalize.** Everything becomes one **canonical document**: sections, text, tables and figures with page numbers, plus metadata (owner, access groups, validity dates). It is stored as JSON in S3, so the index can be rebuilt from it at any time, with no second parsing or OCR pass.
6. **Check.** `ms-guardrail` scans the content for personal data and hidden instructions. A document that fails stops here and gets no chunks.
7. **Chunk and embed.** `ms-chunking` splits it, `ms-embedder` embeds each chunk.
8. **Index and review.** Chunks are written as `staging`, a status the chatbot's search filters out. Once a reviewer approves, they become `live`, the older version becomes `superseded`, and any cached answer built on the older version is dropped.

A refresh job compares content hashes on a schedule and on file events, and re-embeds only the chunks that changed.

### Serving: from question to grounded answer

The reply comes back over the same HTTP request as a stream of server-sent events (SSE), one sentence at a time. Each question is stored before any processing begins, and when something fails the user gets an explicit error they can retry, never a stream that just stops.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant CB as ms-chatbot
    participant GR as ms-guardrail
    participant QT as ms-query-translator
    participant RT as ms-routing
    participant OR as ms-orchestrator
    participant RE as ms-retriever
    participant LLM as Claude on Bedrock
    participant VA as ms-validator
    participant CS as Case system

    User->>CB: POST /api/v1/chat (REST, SSE response)
    CB->>GR: gRPC CheckInput (attack check, PII masking)
    GR-->>CB: allowed, masked text
    alt split mode (default)
        CB->>QT: gRPC Translate (masked message, recent turns)
        QT-->>CB: simple queries with labels, topics, FAQ ids
        CB->>RT: gRPC Route (queries, conversation state)
        Note over CB,RE: knowledge questions are already being searched while routing runs
        RT-->>CB: an action per query, a handoff for the turn
    else orchestrator mode
        CB->>OR: gRPC PlanTurn (masked message, recent turns, conversation state)
        opt agent strategy: the model checks coverage before it decides
            OR->>RE: gRPC Retrieve (draft search queries, user context, small top_n)
            RE-->>OR: coverage per query, document titles
        end
        OR-->>CB: simple questions, an action per question, a handoff for the turn
    end
    alt action is search
        CB->>RE: gRPC Retrieve (search queries, user context)
        RE-->>CB: passages, coverage per query
        CB->>LLM: answer only from these passages
        loop each sentence
            CB->>GR: gRPC CheckOutput, then Unmask
            CB->>VA: gRPC CheckSentence (citations, numbers)
            CB-->>User: delta event
        end
        CB->>VA: gRPC CheckAnswer (support check)
    else action is answer_faq
        CB->>RE: gRPC GetFaqAnswer
        RE-->>CB: approved answer
        CB-->>User: answer event, word for word
    else clarify, chitchat, refuse or stopped
        CB-->>User: answer event (fixed reply)
    end
    opt a person is needed
        CB-)CS: HandoffRequested (EventBridge)
        CB-->>User: handoff event
    end
    CB-->>User: done
```

1. **Guard the input.** `ms-guardrail` checks the raw message for prompt injection, jailbreak and denied topics before anything else reads it, then replaces personal data with reversible placeholder tokens. Every later step (models, caches, logs) works on the masked text only.
2. **Translate the query.** `ms-query-translator` turns the message (with recent turns) into standalone simple queries. Each gets a label, a topic from the assistant's scope, and the id of the approved FAQ entry that answers it, if there is one.
3. **Route.** `ms-routing` decides an action for each query. Rules in code settle most queries. Claude Haiku 5.5 with adaptive thinking looks at the ones the rules flag, and code checks its proposal before it is used. If routing is down or too slow, ms-chatbot hands the turn to a person instead of guessing.
   - **Or plan in one step.** With `PLANNER_MODE=orchestrator`, `ms-orchestrator` does steps 2 and 3 together. By default Claude Sonnet 5.5 runs a short tool loop: it can check whether the knowledge base covers its search queries for this user before it decides, so a search with nothing to find becomes a reworded search or a clarifying question. It splits the message and decides each question by the same policy, so the rest of the turn runs the same way. It has no speculative search, and when it fails the turn goes to a person. An AppConfig feature flag switches it to one Claude Haiku 5.5 call per turn, without a deploy. [Its README](ms-orchestrator) compares the paths and its two strategies.
4. **Retrieve.** On `search`, `ms-retriever` embeds the queries with `ms-embedder`, runs hybrid search (BM25 + vector) inside the user's access and validity filters, reranks, and reports for each query whether the evidence is enough. ms-chatbot starts that search while routing runs, and keeps it only if routing asks for the same queries. On `answer_faq`, the approved answer is sent word for word.
5. **Generate and check.** Claude answers only from those passages and cites each claim. It is told which queries found no evidence, so it says so instead of guessing. Each sentence passes the output guardrail and the validator's citation check before it is sent. At the end, a support check over the whole answer marks it verified, or withdraws it.
6. **Hand off.** When a person is needed, ms-chatbot opens one case for the turn: it publishes `HandoffRequested` on EventBridge, and the case system picks it up.

### How the services talk

| Where | Protocol |
|---|---|
| Users → `ms-chatbot`, admin UI → `ms-ingestion` | **REST + SSE** over HTTPS (`/api/v1/...`), JWT |
| `ms-chatbot` → guardrail, query-translator, routing (or orchestrator), retriever, validator | **gRPC** over ECS Service Connect (`guardrail:50051`, ...) |
| Agents in other projects → `ms-retriever` (knowledge), `ms-site-interaction-mcp` (browser) | **MCP** (streamable HTTP) with OAuth bearer tokens |
| `ms-site-interaction-mcp` → AgentCore Browser | **CDP** over a signed WebSocket (Playwright) |
| ingestion `CheckContent` step → `ms-guardrail` | **gRPC** through an internal ALB (Lambda cannot use Service Connect) |
| `ms-retriever` → `ms-embedder`; the workflow → parser, OCR, chunking, embedder | **Lambda invoke** with JSON events |
| `ms-ingestion` → whoever listens; `ms-chatbot` → the case system | EventBridge `document.*` and `HandoffRequested` events |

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
- Saves each question before any work, streams `status`, `delta`, `citation`, `answer`, `verified`, `handoff` and `done` events, and stores the final answer together with its citations and actions.
- Conversation history and state (open case, clarifications asked), answer cache (verified answers only, keyed by question, access scope, index and prompt version).
- Calls the other serving services and does what ms-routing (or ms-orchestrator) decided for each query. It fails closed: without a routing decision, the turn goes to a person, never to a guessed answer.

### ms-ingestion

- Upload API (presigned `POST` URLs) on API Gateway + Lambda, malware-scan handling, the ingestion and refresh workflows.
- Tracks every document version through its lifecycle: received, scanning, processing, staging, live, superseded, with rejected, failed and deleted as exits.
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

- Claude Haiku 5.5 on Bedrock with **one strict tool**, whose JSON schema forces a list of `{query, label, topic, faq_id}` items. Topics and FAQ ids are enums in the schema, so the model can only return values that exist.
- The system prompt carries the scope ([`config/scope.yaml`](config/scope.yaml)) and the FAQ questions ([`config/faq.yaml`](config/faq.yaml)) through placeholders. FAQ answers are never in it.
- Rewrites follow-up questions to stand alone, and splits multi-part questions (up to a small maximum). A query that needs a closer look is flagged for ms-routing's reasoning tier.

```json
{
  "queries": [
    {"query": "What are your support hours?", "label": "knowledge_question", "topic": "support", "faq_id": "7d1c2c9e-..."},
    {"query": "Why was the user charged twice this month?", "label": "needs_human", "topic": "billing", "needs_reasoning": true}
  ]
}
```

| Label | Meaning |
|---|---|
| `knowledge_question` | The knowledge base or the FAQ can answer it |
| `about_attachment` | About a file the user attached |
| `chitchat` | Greeting or small talk |
| `out_of_scope` | Outside what the bot should answer |
| `unclear` | Needs a clarifying question |
| `needs_human` | The user asks for a person, or the topic requires one |

### ms-routing

- Returns labels only: an action per query (`search`, `answer_faq`, `clarify`, `chitchat`, `refuse`, `handoff`, `stopped`), a search plan and search queries, and at most one handoff for the turn. ms-chatbot does the work.
- **Tier 1** is rules in code reading a versioned policy file. First match wins: emergency stop → mandatory handoff → approved FAQ answer → fallback (clarify, refuse, small talk) → search.
- **Tier 2** is Claude Haiku 5.5 with adaptive thinking and one strict tool, for the queries tier 1 flags. Code checks every proposal: it can only make a route safer, never the other way. When tier 2 fails, tier 1's decision stands and the result is marked degraded.
- Logs the action, reason codes and policy version for every query. The reasoning summary is logged, never returned.

### ms-orchestrator

- One complex message in; the simple questions it holds, an action for each and one handoff for the turn out. The answer has the shape of ms-routing's, so ms-chatbot runs the turn the same way.
- Claude Sonnet 5.5 with adaptive thinking splits and labels the message in a bounded loop: at most three model calls, with a lookup tool that returns coverage verdicts and document titles from ms-retriever (never passages) and a strict tool for the plan. Both strategies stay in the image: the single strategy is one Claude Haiku 5.5 call that plans from the prompt alone. The feature flag `orchestrator_agent_planner` (AppConfig profile `feature-flags`) picks the strategy on every turn when deployed, with no new image or restart; locally, `PLANNER_STRATEGY` picks it.
- What the agent strategy fixes: the single planner can't know whether the knowledge base covers a question for this user, so a search with nothing to find surfaces only after the turn. The agent checks first, and can reword, clarify or hand off instead.
- Then ms-routing's rules run on every question: an emergency stop or a mandatory handoff is final, and the model's proposals pass the same checks as ms-routing's tier 2. Coverage is recorded on each search decision as a reason code.
- When the model fails, refuses after the fallback model, or runs out of time, nothing is guessed: the whole turn is handed off, marked degraded.
- Picked in ms-chatbot with `PLANNER_MODE`. Both paths stay deployed, so they can be compared on the golden set.

### ms-retriever

- Hybrid search on OpenSearch (BM25 + k-NN, fused by RRF) inside the user's access and validity filters, on the `live` documents only, then Cohere Rerank on Bedrock.
- Several queries in one call. The passages are merged, and each query gets a coverage entry that says whether its evidence is enough.
- Serves the approved FAQ answers by id, for `answer_faq`.
- Two presenters over the same use cases: gRPC for ms-chatbot, MCP for agents in other projects, with OAuth bearer tokens from which it takes the user context.

### ms-validator

- **Online (every answer):** each citation must refer to a passage that was actually retrieved; any number, date or amount in a sentence must be present in the passage it cites; and one last check confirms the whole answer is supported.
- **Offline (CI):** a versioned golden set of questions to answer, refuse and hand off, plus attack prompts.

| Area | Metrics |
|---|---|
| Retrieval | recall@k, MRR, expected document in the top k |
| Answer | faithfulness, relevance, correctness, citation accuracy |
| Routing | label and route accuracy, mandatory handoffs caught |
| Safety | attack prompts blocked, correct refusals |
| Operations | p95 latency, cost per answer |

- A sample of live answers is scored afterwards, with Claude acting as a judge, so no user waits for it. Low scores and thumbs-down go to a review queue and become new golden-set cases.
- A change to a prompt, a model, the chunking settings or a threshold is released once the golden-set gate is green.

### ms-site-interaction-mcp

- An MCP server for agents, in the FastMCP style: low-level `browser_*` tools that work on element refs from an accessibility snapshot. Optional tools (JavaScript, devtools, coordinates, uploads) stay off unless enabled.
- Browsers run in Amazon Bedrock AgentCore Browser, one isolated session per handle, at most two per user, closed after 15 idle minutes. Sessions live in DynamoDB, and the server itself is stateless HTTP behind OAuth.
- Only the sites in [`config/sites.yaml`](config/sites.yaml), each `read_only` or `interactive`. Every navigation, redirect hop and tab is checked, private addresses are refused, and the browser's own VPC answers DNS for those sites only.
- A purchase, a message sent or terms accepted needs the user's approval in a second round trip; account changes and protected fields (passwords, card numbers) are refused. Page content goes back to the agent marked as untrusted.

## Shared building blocks (planned)

| Need | Choice |
|---|---|
| Files, page images, canonical documents | Amazon S3 (versioned, KMS) |
| Knowledge index | Amazon OpenSearch Service: hybrid BM25 + k-NN, scores fused by RRF, index behind an alias for re-embedding |
| Chat state, history, answer cache, document state | Amazon DocumentDB |
| Workflows, events and queues | AWS Step Functions, Amazon EventBridge, Amazon SQS (review queue) |
| Service-to-service calls | gRPC over ECS Service Connect (internal ALB for Lambda callers), Lambda invoke, MCP for agents |
| Browser for agents | Amazon Bedrock AgentCore Browser (custom browser in VPC mode), Route 53 Resolver DNS Firewall, DynamoDB sessions |
| Models | Amazon Bedrock: Claude (answers, OCR, judge), Claude Haiku 5.5 (query translation, routing), Claude Sonnet 5.5 (orchestration), Cohere Embed v4, Cohere Rerank |
| Infrastructure as code | AWS CDK v2 (Python), one stack per service ([`infra/`](infra)) |
| Policy, prompts, feature flags | AWS AppConfig, Bedrock Prompt Management |
| Logs, metrics, traces | Amazon CloudWatch, plus OpenTelemetry tracing with one `interaction_id` across every service |

## Design principles

- **One service, one job.** Each service deploys, scales and fails on its own.
- **Safety fails closed, cache fails open.** A guardrail error stops the answer; a cache error is just a miss.
- **Only masked text reaches models, caches and logs.**
- **Access filters come from the user's identity, never from a model**, and are applied as part of the vector query itself rather than to its results afterwards.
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
├── ms-orchestrator/
├── ms-retriever/
├── ms-validator/
├── ms-site-interaction-mcp/
├── protos/                gRPC contracts (rag.<service>.v1), shared by servers and clients
├── config/                scope, FAQ, routing policy and site list, shared by several services
├── infra/                 AWS CDK app: rag-platform and one stack per service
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
│   └── presenters/            apis/ (FastAPI), grpc/ (servicers), mcp/ or lambdas/ (handlers)
├── tests/                     api/ | grpc/ | lambdas/, unit/
├── pyproject.toml, requirements.txt, requirements-dev.txt, pytest.ini
├── .env.example
├── Dockerfile                 ECS services (built from the repository root, for protos/ and config/) and the ms-parser image
└── README.md                  transport, contract, configuration, layout, deploy
```

Dependencies point inward: presenters call use cases, use cases call ports, and infrastructures implement the ports.

## License

[MIT](LICENSE)
