# ms-routing

Decides what ms-chatbot does with each simple query of a turn, and returns that decision as labels: an action, a plan, search queries, an FAQ id, handoff reasons. It never searches, answers, writes text for the user or opens a case. ms-chatbot does the work.

Routing has two tiers. **Tier 1** is the policy's rules, in code: fast, deterministic and the same for every model. **Tier 2** is Claude Haiku 5.5 with adaptive thinking, for the queries tier 1 flags. Code checks every tier-2 proposal before it is used, and when tier 2 fails, tier 1's decision stands.

> **Template:** the structure, contract and configuration are in place, and the rules are written. Tests and parts of the adapters are still `TODO`.

## Contract

This is an internal gRPC service, called by ms-chatbot. The contract is [`rag.routing.v1.RoutingService/Route`](../protos/rag/routing/v1/routing.proto).

```bash
# The user context comes from the verified token in ms-chatbot, never from a model.
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "user": {"user_id": "u_1", "tenant": "acme", "roles": ["customer"]},
  "masked_message": "What are your support hours? Is Pro cheaper than Team per user? And I was charged twice.",
  "state": {"clarifications_asked": 0},
  "queries": [
    {"question_id": "q1", "query": "What are your support hours?", "label": "knowledge_question", "topic": "support",
     "faq_id": "7d1c2c9e-4f0a-4d5e-9a57-1f0b6c3e8a21", "faq_question": "What are your support hours?"},
    {"question_id": "q2", "query": "Is the Pro plan cheaper than the Team plan per user?", "label": "knowledge_question",
     "topic": "plans_and_pricing", "needs_reasoning": true, "reasoning_hints": ["multiple_intents"]},
    {"question_id": "q3", "query": "The user was charged twice.", "label": "knowledge_question", "topic": "billing",
     "needs_reasoning": true, "reasoning_hints": ["sensitive_topic"]}
  ]
}' localhost:50051 rag.routing.v1.RoutingService/Route
```

```json
{
  "policyVersion": "2026-12-17.1",
  "scopeVersion": "2026-12-17.1",
  "turn": {"handoff": {"reasons": ["personal_case"], "priority": "PRIORITY_NORMAL", "queue": "billing"}},
  "parts": [
    {"questionId": "q1", "action": "ACTION_ANSWER_FAQ", "tier": "TIER_RULES", "topic": "support",
     "reasons": ["faq.match"], "faqId": "7d1c2c9e-4f0a-4d5e-9a57-1f0b6c3e8a21"},
    {"questionId": "q2", "action": "ACTION_SEARCH", "tier": "TIER_REASONED", "topic": "plans_and_pricing",
     "reasons": ["reasoned.answerable"], "plan": "PLAN_COMPARE",
     "searchQueries": ["Pro plan price per user", "Team plan price per user"]},
    {"questionId": "q3", "action": "ACTION_HANDOFF", "tier": "TIER_REASONED", "topic": "billing",
     "reasons": ["reasoned.needs_person", "signal.personal_case"],
     "signals": [{"type": "SIGNAL_TYPE_PERSONAL_CASE", "strength": "STRENGTH_STRONG", "quote": "I was charged twice", "quoteVerified": true}],
     "handoff": {"reasons": ["personal_case"], "priority": "PRIORITY_NORMAL", "queue": "billing"}}
  ],
  "modelId": "anthropic.claude-haiku-5-5",
  "promptVersion": "routing-2026-12-17.1"
}
```

| Action | ms-chatbot then |
|---|---|
| `SEARCH` | Retrieves evidence for `search_queries` (through ms-retriever) following `plan`, and answers from it |
| `ANSWER_FAQ` | Fetches the approved answer of `faq_id` from ms-retriever and sends it word for word |
| `CLARIFY` | Asks for the missing detail, from its own reply templates |
| `CHITCHAT` | Sends a short social reply; no search |
| `REFUSE` | Declines politely and says what the assistant covers |
| `HANDOFF` | Offers a person and opens one case for the turn, from `turn.handoff` |
| `STOPPED` | Says the topic is not available right now and offers a person |

When `turn.hold_answers` is true, ms-chatbot answers nothing in the turn: a strong complaint, incident or legal risk goes to a person first. Label, topic and hints are sent as text, so a new translator value never breaks this contract.

## Tier 1: the rules

Checked in this order for each query:

| Order | Check | Action | Reason code |
|---|---|---|---|
| 1 | Emergency stop: the topic, label or a phrase is switched off | `STOPPED` (final) | `stop.topic`, `stop.label`, `stop.keyword` |
| 2 | Hard handoff: the label is `needs_human`, or a hard phrase matches. Before any FAQ match | `HANDOFF` (final) | `label.needs_human`, `keyword.<reason>` |
| 3 | The topic is a refused topic of the scope | `REFUSE` | `topic.refused` |
| 4 | A `knowledge_question` with an FAQ match | `ANSWER_FAQ` | `faq.match` |
| 5 | The label's action. `CLARIFY` becomes `HANDOFF` at the clarify limit | by label | `label.<label>`, `clarify_limit` |

An unknown label goes to `CLARIFY`. Hard phrases are also checked on the whole masked message, because the translator may have rewritten them away; a match there hands off the turn.

Unless the decision is final, tier 1 sends the query to tier 2 when any of these hold: the translator set `needs_reasoning`; a review phrase matches; the label is `unclear` or unknown; a `knowledge_question` has topic `other`; or the conversation has an open case, an earlier refusal or an earlier clarifying question. Accuracy matters more than cost here, so tier 2 also audits a sample of the other queries (`AUDIT_SAMPLE_RATE`) in the background. The audit logs whether the two tiers agree and never changes an answer.

## Tier 2: reasoning

- **Model:** Claude Haiku 5.5 on Bedrock, `effort: medium`, `thinking: {type: adaptive, display: summarized}`. The reasoning summary goes to the logs with the `interaction_id`, never to the caller.
- **One static strict tool, `submit_routing_decision`, with `tool_choice: auto`.** A forced tool choice would skip thinking. The schema never changes between requests, so the prompt cache holds; question ids and topics are checked in code instead of enums.
- **One call per turn** for all flagged queries. It sees the masked message, recent turns, the conversation state, the scope and, for each query, the translator's labels and the FAQ candidate's question.
- **Signals:** `personal_case`, `advice_request`, `complaint`, `incident`, `legal_risk`, `human_requested`, `vulnerability`, `missing_detail`, each `weak` or `strong`, with a quote from the message.

Code then checks each proposal:

- A strong handoff signal makes the action `HANDOFF`, whatever the model chose. A quote that is not in the masked message keeps its signal with `quote_verified: false`: a missed handoff costs more than an extra one.
- A strong `missing_detail` turns a search or FAQ answer into `CLARIFY`; the clarify limit applies.
- `ANSWER_FAQ` without an FAQ candidate becomes `SEARCH`. Tier 2 can never pick an entry itself.
- An unknown topic keeps the translator's topic. Search queries are deduplicated and capped at `max_search_queries`.
- Tier 2 cannot return `STOPPED`, and never sees a final decision.

If tier 2 fails, declines, runs out of tokens or times out (`ROUTER_TIMEOUT_SECONDS`), the flagged queries keep tier 1's decision with tier `DEGRADED` and `degraded: true`.

## The turn

Every handoff of the turn merges into one `turn.handoff`: reasons combined, the highest priority, and the queue of the first handoff's topic. Priorities and queues come from the policy. `hold_answers` is set by a strong exclusive signal (`complaint`, `incident`, `legal_risk`) or by a hard phrase of those kinds anywhere in the message.

## Policy and scope

- The rules live in [`config/policy.yaml`](../config/policy.yaml) (AppConfig profile `routing-policy`). ms-orchestrator reads the same file, so both planning paths decide by the same rules.
- The topics live in [`config/scope.yaml`](../config/scope.yaml) (profile `assistant-scope`), which is shared with ms-query-translator.
- Both are versioned in Git and deployed through AWS AppConfig, so a change rolls out gradually and rolls back in one step, without a redeploy.
- Both are reloaded every `CONFIG_REFRESH_SECONDS`. When a reload fails, the last good version stays in force.
- If either has never loaded, the service does not start. `Route` then fails with `UNAVAILABLE`, and ms-chatbot offers a person instead of guessing a route.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Bedrock and AppConfig Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `POLICY_SOURCE`, `POLICY_FILE` | `file`, `config/policy.yaml` | Where the policy comes from |
| `SCOPE_SOURCE`, `SCOPE_FILE` | `file`, `config/scope.yaml` | Where the scope comes from |
| `APPCONFIG_APPLICATION`, `APPCONFIG_ENVIRONMENT` | `rag`, `dev` | AppConfig identifiers |
| `POLICY_PROFILE`, `SCOPE_PROFILE` | `routing-policy`, `assistant-scope` | AppConfig profiles |
| `CONFIG_REFRESH_SECONDS` | `60` | How often the policy and the scope are reloaded |
| `ROUTER_MODEL_ID` | `anthropic.claude-haiku-5-5` | Model of tier 2 |
| `ROUTER_EFFORT` | `medium` | `output_config.effort` |
| `ROUTER_THINKING_DISPLAY` | `summarized` | `summarized` or `omitted` |
| `ROUTER_MAX_TOKENS` | `8000` | Output limit per call, thinking included |
| `ROUTER_TIMEOUT_SECONDS` | `8` | Tier-2 call timeout; keep it under ms-chatbot's `ROUTING_TIMEOUT_SECONDS` |
| `ROUTER_MAX_RETRIES` | `1` | SDK retries |
| `HISTORY_TURNS` | `6` | Turns shown to tier 2 |
| `AUDIT_SAMPLE_RATE` | `0.2` | Share of rule-decided queries audited by tier 2 |

## Layout

```
server.py                      starts the gRPC server
src/
├── configs/settings.py
├── domains/                   actions, signals, decisions; the policy; tier-1 rules; checks on tier-2
│                              proposals; the turn merge; the reasoning prompt
├── applications/              RouteQueries use case; PolicySource, ScopeSource and Reasoner ports; DTOs, errors
├── infrastructures/
│   ├── configs/               file and AppConfig loaders, parsers, the refreshing source
│   └── llms/                  Claude on Bedrock with adaptive thinking and the submit_routing_decision tool
└── presenters/grpc/           server, servicer, error mapping, metadata, health check
generated/                     gRPC code generated from protos/ (not committed)
tests/                         grpc/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-routing/Dockerfile -t ms-routing .   # from the repository root
```

It runs on ECS Fargate behind ECS Service Connect as `routing:50051`. The stack is `rag-routing` in the CDK app under [`infra/`](../infra/README.md).
