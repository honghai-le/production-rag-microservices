# ms-chatbot

Serves the RAG system. It owns the chat API and the conversation state. It calls the other serving services in order, carries out what ms-routing decided for each query, asks Claude for a cited answer from ms-retriever's passages, and streams the reply to the user over server-sent events (SSE).

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Transport

| Direction | Protocol | Why |
|---|---|---|
| User → ms-chatbot | **REST + SSE** over HTTPS, through the public ALB | Browsers and the web app speak it natively. One request streams the whole answer. |
| ms-chatbot → guardrail, query-translator, routing (or orchestrator), retriever, validator | **gRPC** through ECS Service Connect (`guardrail:50051`, ...) | Typed contracts from [`protos/`](../protos), deadlines on every call, one long-lived HTTP/2 channel per service |
| ms-chatbot → case system | **EventBridge** `HandoffRequested` event | The case system is outside this repo; one event per handoff, masked text only |
| ms-chatbot → DocumentDB, Bedrock | AWS SDKs and drivers | |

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
| `status` | `{"stage": "checking" \| "understanding" \| "searching" \| "writing" \| "verifying", "question_id": "q1"}` | A stage starts (`question_id` from `searching` on) |
| `delta` | `{"question_id": "q1", "text": "One checked sentence. "}` | A sentence passed the output checks |
| `citation` | `{"question_id": "q1", "marker": "S1", "document_id": "...", "title": "...", "page": 3, "uri": "..."}` | A source is cited for the first time |
| `answer` | `{"question_id": "q2", "action": "answer_faq" \| "clarify" \| "chitchat" \| "refuse" \| "stopped", "text": "...", "faq_id": "..."}` | A query answered in one piece |
| `verified` | `{"question_id": "q1", "supported": true}` | The support check passed |
| `retract` | `{"question_id": "q1", "reason": "not_supported", "replacement": "..."}` | The support check failed or the model declined; the client replaces that query's streamed answer |
| `handoff` | `{"handoff_id": "h_...", "priority": "normal" \| "high" \| "urgent", "queue": "billing", "text": "..."}` | A person takes over: at most one per turn |
| `error` | `{"code": "...", "retryable": true}` | Any failure. The stream never just goes silent. |
| `done` | `{"interaction_id": "it_123"}` | Always the last event |

A message with two questions gets two answers in one stream, told apart by `question_id` (`q1`, `q2`, ... in the order the translator found them).

Each event has an `id`, so a client that reconnects with `Last-Event-ID` misses nothing. A keep-alive comment is sent every `SSE_PING_SECONDS`, so proxies don't close an idle stream.

## Flow of one question

1. **Save the question** with status `received` and a new `interaction_id`, before any other work.
2. **ms-guardrail `CheckInput`.** If the message is blocked, send an `answer` with a refusal, then `done`. Every later step uses the masked text only.
3. **Answer cache.** If there is a verified answer for the same masked question, access scope, index, prompt, policy and FAQ versions, replay it.
4. **ms-query-translator `Translate`** returns standalone queries, each with a label, a topic, an FAQ match (id and question, never the answer) and reasoning hints. This service numbers them `q1`, `q2`, ...
5. **Speculative search.** For each knowledge question without an FAQ match, ms-retriever `Retrieve` starts at once with the query as written. It is used only if ms-routing then returns `SEARCH` with that same query; any other decision cancels it. The access filter applies as always.
6. **ms-routing `Route`**, with the masked message, the recent turns and the conversation state (case open, clarifications asked, refused before). It returns an action per query and one decision for the turn. It only labels; this service does the work.

   With `PLANNER_MODE=orchestrator`, steps 4 to 6 are one call: **ms-orchestrator `PlanTurn`** gets the masked message, the recent turns and the conversation state, and returns the queries (`q1`, `q2`, ...) with their decisions, in the same shape as `Route`. Nothing is searched ahead (step 5), because the queries only arrive with the decisions. Steps 7 to 11 are the same in both modes.
7. **Hold.** If the turn says `hold_answers` (a strong complaint, incident or legal risk), answer nothing: send one `handoff` event and stop.
8. **Each query, in order:**

   | Action | What this service does |
   |---|---|
   | `search` | ms-retriever `Retrieve` with routing's search queries (or the speculative result). No covered query → ask for details, never guess. Some covered → Claude answers those and says which part it could not find. Then the sentence gate and the support check below. |
   | `answer_faq` | ms-retriever `GetFaqAnswer`: the reviewed answer, word for word, in one `answer` event. An entry that is gone, expired or not for this user falls back to `search`. |
   | `clarify`, `chitchat`, `refuse`, `stopped` | A fixed reply from [`replies.py`](src/domains/prompts/replies.py). No model call. |
   | `handoff` | Nothing here: it is part of the turn's handoff (step 9). |

   For `search`:
   - **Generate.** Claude streams an answer that uses only the numbered passages and cites them as `[S1]`.
   - **Sentence gate.** Each finished sentence goes through ms-guardrail `CheckOutput` and ms-validator `CheckSentence` in parallel, then ms-guardrail `Unmask`, then out to the user as a `delta`.
   - **Support check.** ms-validator `CheckAnswer` runs on the whole answer and returns `verified` or `retract`.
9. **Handoff.** If any query was handed off, publish one `HandoffRequested` event for the turn (reasons merged, highest priority, the policy's queue) and send one `handoff` event.
10. **Conversation state.** Count a clarification, reset the count after an answer, and mark an open case or a refusal. The next turn sends it to ms-routing.
11. **Save the answer** with its actions, sources, FAQ ids, handoff id, model, prompt and policy versions. The translation and the routing decision are stored as checkpoints of the interaction. Cache it only if every streamed answer is verified and nothing was handed off.

### Failure rules

| What failed | Result |
|---|---|
| A guardrail call | The answer stops: fail closed |
| ms-routing or ms-orchestrator, or a response for other queries | The turn goes to a person (`handoff` event). A route is never guessed. |
| A speculative search | Ignored: the real search runs |
| A cache read or write, a checkpoint | Logged; the answer goes on: fail open |
| Anything else | An `error` event, then `done` |

gRPC calls retry only `UNAVAILABLE`, at most 3 attempts, inside the call's deadline. `ROUTING_TIMEOUT_SECONDS` is longer than ms-routing's own reasoning timeout, so a slow reasoning call degrades to the rules inside ms-routing before this service gives up on it. `ORCHESTRATOR_TIMEOUT_SECONDS` is longer than ms-orchestrator's model timeout for the same reason.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `ROOT_PATH`, `API_PREFIX` | `""`, `/api/v1` | ASGI root path and route prefix |
| `CORS_ALLOWED_ORIGINS` | `[]` | Web app origins (JSON list). Credentials are allowed, so never `["*"]` |
| `SSE_PING_SECONDS` | `15` | Keep-alive interval |
| `AWS_REGION` | `us-east-1` | Region of Bedrock, EventBridge and Secrets Manager |
| `PLANNER_MODE` | `split` | `split`: ms-query-translator, then ms-routing. `orchestrator`: one ms-orchestrator call |
| `GUARDRAIL_TARGET`, `QUERY_TRANSLATOR_TARGET`, `ROUTING_TARGET`, `ORCHESTRATOR_TARGET`, `RETRIEVER_TARGET`, `VALIDATOR_TARGET` | `guardrail:50051`, ... | gRPC addresses (Service Connect names) |
| `GRPC_TIMEOUT_SECONDS` | `5` | Deadline of each internal gRPC call |
| `ROUTING_TIMEOUT_SECONDS` | `12` | Deadline of `Route`, above ms-routing's reasoning timeout |
| `ORCHESTRATOR_TIMEOUT_SECONDS` | `30` | Deadline of `PlanTurn`, above ms-orchestrator's own deadline (25 s for its agent loop) |
| `RETRIEVE_TIMEOUT_SECONDS` | `10` | Deadline of `Retrieve` and `GetFaqAnswer` |
| `CHECK_ANSWER_TIMEOUT_SECONDS` | `30` | Deadline of `CheckAnswer` (it calls a judge model) |
| `GRPC_MAX_MESSAGE_BYTES` | 4 MiB | Largest gRPC message |
| `RETRIEVE_TOP_N` | `8` | Passages sent to the model for one query |
| `SPECULATIVE_SEARCH` | `true` | Split mode: search knowledge questions while ms-routing decides |
| `CASE_EVENT_BUS` | | EventBridge bus of `HandoffRequested` events |
| `DEFAULT_HANDOFF_QUEUE` | `general` | Queue when the policy set none (routing unavailable) |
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
├── domains/                 queries, routing decisions, evidence, stream events, sentence splitting, prompts, replies
├── applications/
│   ├── dtos/                chat, conversation, feedback
│   ├── ports/               guardrail, query translator, router, orchestrator, retriever, validator, answer model,
│   │                        case intake, stores
│   ├── use_cases/           chat (the whole flow), replay_events, cancel_chat, get_conversation, submit_feedback
│   └── errors.py
├── infrastructures/
│   ├── grpc_clients/        one channel per service; guardrail, translator, routing, orchestrator, retriever, validator
│   ├── cases/               HandoffRequested events on EventBridge
│   ├── llms/                Claude answer model (streaming)
│   ├── stores/              DocumentDB interactions and checkpoints, conversation state, events, answer cache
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

It runs on ECS Fargate behind an internet-facing ALB. The ALB listens on HTTPS, with an idle timeout of at least 300 s for SSE. The service joins Service Connect as a client only: it calls the gRPC services by name (five in split mode, four in orchestrator mode) and serves nothing on the mesh. The stack is `rag-chatbot` in the CDK app under [`infra/`](../infra/README.md).
