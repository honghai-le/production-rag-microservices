# ms-chatbot

Serves the RAG system. It owns the chat API and the conversation state. It calls the other serving services in order, retrieves evidence (hybrid search and rerank), asks Claude for a cited answer, and streams the answer back as server-sent events (SSE).

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Transport

| Direction | Protocol | Why |
|---|---|---|
| User → ms-chatbot | **REST + SSE** over HTTPS, through the public ALB | Browsers and the web app speak it natively. One request streams the whole answer. |
| ms-chatbot → guardrail, query-translator, routing, validator | **gRPC** through ECS Service Connect (`guardrail:50051`, ...) | Typed contracts from [`protos/`](../protos), deadlines on every call, one long-lived HTTP/2 channel per service |
| ms-chatbot → ms-embedder | **Lambda invoke** (boto3) | ms-embedder is a Lambda function |
| ms-chatbot → OpenSearch, DocumentDB, Bedrock | AWS SDKs and drivers | |

## REST API

Every call except `/health` needs a bearer token from the identity provider. The user, tenant and groups come from that token, never from the body.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/chat` | Asks a question. The response is an SSE stream. |
| `GET /api/v1/chat/{interaction_id}/events` | Reconnects to an answer that is still running, or replays a finished one. `Last-Event-ID` (sent by `EventSource`) or `?after=<event_id>` skips the events the client already has. |
| `POST /api/v1/chat/{interaction_id}/cancel` | Stops an answer (`202`). |
| `GET /api/v1/conversations/{conversation_id}` | Returns the history of one conversation. |
| `POST /api/v1/feedback` | Records a thumbs up or down, with an optional comment (`202`). It goes to ms-validator's review queue. |
| `GET /health` | Liveness, for the ALB. |

```bash
curl -N https://chat.example.com/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"conversation_id": "c_42", "message": "What is the refund policy for annual plans?", "attachment_ids": []}'
```

The chat request is a `POST`, not a browser `EventSource` (which can only `GET`). The web app reads the stream with `fetch` and a stream reader.

### SSE events

| Event | Data | When |
|---|---|---|
| `status` | `{"stage": "checking" \| "understanding" \| "searching" \| "writing" \| "verifying"}` | A stage starts |
| `delta` | `{"text": "One checked sentence. "}` | A sentence passed the output checks |
| `citation` | `{"marker": "S1", "document_id": "...", "title": "...", "page": 3, "uri": "..."}` | A source is cited for the first time |
| `answer` | `{"text": "...", "scenario": "fixed_answer" \| "clarify" \| "refuse" \| "handoff" \| "chitchat"}` | A scenario answered in one piece |
| `verified` | `{"supported": true}` | The support check passed |
| `retract` | `{"reason": "not_supported", "replacement": "..."}` | The support check failed, and the client replaces the streamed answer |
| `error` | `{"code": "...", "retryable": true}` | Any failure. The stream never just goes silent. |
| `done` | `{"interaction_id": "it_123"}` | Always the last event |

Each event has an `id`, so a client that reconnects with `Last-Event-ID` misses nothing. A keep-alive comment is sent every `SSE_PING_SECONDS`, so proxies don't close an idle stream.

## Flow of one question

1. **Save the question** with status `received` and a new `interaction_id`, before any other work.
2. **ms-guardrail `CheckInput`.** If the message is blocked, send an `answer` with a refusal, then `done`. From here on only masked text is used.
3. **Answer cache.** If there is a verified answer for the same masked question, access scope, index version and prompt version, replay it.
4. **ms-query-translator `Translate`** returns labeled simple queries.
5. **ms-routing `Route`** returns one scenario per query. Scenarios other than RAG answer in a single `answer` event.
6. **Retrieve** (RAG scenario):
   - Embed the queries through **ms-embedder**.
   - Run BM25 and k-NN on OpenSearch, with the access filter inside both queries.
   - Fuse the results with RRF and rerank them with Cohere Rerank 3.5.
7. **Sufficiency gate.** If there is too little evidence (the top rerank score is under `MIN_RERANK_SCORE`), ask a clarifying question or hand off. Never guess.
8. **Generate.** Claude streams an answer that uses only the numbered passages and cites them as `[S1]`.
9. **Sentence gate.** Each finished sentence goes through:
   - ms-guardrail `CheckOutput` and ms-validator `CheckSentence`, run in parallel;
   - then ms-guardrail `Unmask`;
   - then out to the user as a `delta`.
10. **Support check.** ms-validator `CheckAnswer` runs on the whole answer and returns `verified` or `retract`.
11. **Save the answer** with its sources, route, model, prompt and policy versions. Cache it only if it is verified.

### Failure rules

| What failed | Result |
|---|---|
| A guardrail call | The answer stops: fail closed |
| A cache read or write | Treated as a cache miss: fail open |
| Anything else | An `error` event, then `done` |

gRPC calls retry only `UNAVAILABLE`, at most 3 attempts, inside the call's deadline.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `ROOT_PATH`, `API_PREFIX` | `""`, `/api/v1` | ASGI root path and route prefix |
| `CORS_ALLOWED_ORIGINS` | `[]` | Web app origins (JSON list). Credentials are allowed, so never `["*"]` |
| `SSE_PING_SECONDS` | `15` | Keep-alive interval |
| `AWS_REGION` | `us-east-1` | Region of Bedrock, Lambda and OpenSearch |
| `GUARDRAIL_TARGET`, `QUERY_TRANSLATOR_TARGET`, `ROUTING_TARGET`, `VALIDATOR_TARGET` | `guardrail:50051`, ... | gRPC addresses (Service Connect names) |
| `GRPC_TIMEOUT_SECONDS` | `5` | Deadline of each internal gRPC call |
| `CHECK_ANSWER_TIMEOUT_SECONDS` | `30` | Deadline of `CheckAnswer` (it calls a judge model) |
| `GRPC_MAX_MESSAGE_BYTES` | 4 MiB | Largest gRPC message |
| `EMBEDDER_FUNCTION_NAME` | | ms-embedder Lambda function |
| `OPENSEARCH_HOST` | | OpenSearch domain endpoint, without `https://` |
| `OPENSEARCH_INDEX_ALIAS` | `knowledge-live` | Alias that serving reads. It is switched when the index is rebuilt for a new embedding |
| `RERANK_MODEL_ID` | `cohere.rerank-v3-5:0` | Bedrock rerank model |
| `CANDIDATES_PER_QUERY` | `40` | Hits taken from each of BM25 and k-NN |
| `RERANK_TOP_N` | `8` | Passages sent to the model |
| `MIN_RERANK_SCORE` | `0.3` | Sufficiency gate |
| `ANSWER_MODEL_ID` | `anthropic.claude-opus-5-5` | Bedrock model ID for answers |
| `ANSWER_EFFORT` | `medium` | `output_config.effort` |
| `ANSWER_MAX_TOKENS` | `4096` | Output limit |
| `ANSWER_TIMEOUT_SECONDS` | `60` | Timeout of one answer stream |
| `MAX_RETRIES` | `2` | SDK retries |
| `HISTORY_TURNS` | `6` | Recent turns used to understand a follow-up |
| `MONGO_URI_SECRET_ID`, `MONGO_DATABASE` | `chatbot` | DocumentDB connection string secret, database |
| `ANSWER_CACHE_TTL_SECONDS` | `86400` | How long verified answers are reused |
| `JWT_ISSUER`, `JWT_AUDIENCE`, `JWT_JWKS_URL` | | Token verification |

The answer prompt's version (`PROMPT_VERSION` in [`src/domains/prompts/answer.py`](src/domains/prompts/answer.py)) is logged with every answer and is part of the cache key.

## Layout

```
server.py                    uvicorn entry point: create_app()
src/
├── configs/settings.py
├── domains/                 Interaction, Evidence, StreamEvent, RRF fusion, sentence splitting, prompts
├── applications/
│   ├── dtos/                chat, conversation, feedback
│   ├── ports/               guardrail, query translator, router, validator, retrieval, answer model, stores
│   ├── use_cases/           chat (the whole flow), retrieve_evidence, replay_events, cancel_chat,
│   │                        get_conversation, submit_feedback
│   └── errors.py
├── infrastructures/
│   ├── grpc_clients/        one channel per service; guardrail, translator, routing, validator clients
│   ├── embedders/           ms-embedder Lambda client
│   ├── search/              OpenSearch hybrid search, Cohere Rerank on Bedrock
│   ├── llms/                Claude answer model (streaming)
│   ├── stores/              DocumentDB conversations, events, answer cache
│   ├── auth/                JWT verifier (JWKS)
│   ├── aws/                 Secrets Manager
│   └── context.py           request id for logs and outgoing metadata
└── presenters/apis/
    ├── app.py               create_app(): lifespan builds the clients once, CORS, request id, routes
    ├── routes/              chat (SSE), conversations, feedback, health
    ├── models/              request and response bodies (pydantic)
    ├── dependencies/        token check, use case providers
    ├── middlewares/         request id
    └── exception_handlers.py
generated/                   gRPC client code generated from protos/ (not committed)
tests/                       api/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-chatbot/Dockerfile -t ms-chatbot .   # from the repository root
docker run --env-file ms-chatbot/.env.example -p 8000:8000 ms-chatbot
```

The service runs on ECS Fargate behind an internet-facing ALB ([`Dockerfile`](Dockerfile), [`template.yaml`](template.yaml)). The ALB listens on HTTPS, with an idle timeout of at least 300 s for SSE. The service joins Service Connect as a client only: it calls the four gRPC services by name and serves nothing on the mesh.
