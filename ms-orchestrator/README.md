# ms-orchestrator

Takes one complex user message and returns what ms-chatbot should do with it: the simple questions it holds, a decision for each (an action, a plan, search queries, an FAQ id, handoff reasons) and one decision for the turn. It does in one model call what ms-query-translator and ms-routing do in two, and it decides by the same policy file, so the answer has the same shape as ms-routing's. Like ms-routing, it returns labels only. It never searches, answers, writes text for the user or opens a case.

ms-chatbot picks the planning path with `PLANNER_MODE`:

| `PLANNER_MODE` | Calls | Good for |
|---|---|---|
| `split` (default) | ms-query-translator, then ms-routing | Scaling and tuning the two steps apart; rules settle most turns without the reasoning model; a speculative search can start right after translation |
| `orchestrator` | ms-orchestrator | One model call that sees the whole message while it splits and decides; one prompt and one service to run |

Both paths read [`config/policy.yaml`](../config/policy.yaml) and [`config/scope.yaml`](../config/scope.yaml), and return the same actions, tiers, signals and handoffs, so ms-chatbot runs the turn the same way after either one.

> **Template:** the structure, contract and configuration are in place, and the rules are written. Tests and parts of the adapters are still `TODO`.

## Contract

This is an internal gRPC service, called by ms-chatbot. The contract is [`rag.orchestrator.v1.OrchestratorService/PlanTurn`](../protos/rag/orchestrator/v1/orchestrator.proto). It reuses the decision messages of `rag.routing.v1` and the label of `rag.query_translator.v1`.

```bash
# The user context comes from the verified token in ms-chatbot, never from a model.
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "user": {"user_id": "u_1", "tenant": "acme", "roles": ["customer"]},
  "masked_message": "When is support open? Is Pro cheaper than Team per user? Also I was charged twice last month.",
  "state": {"clarifications_asked": 0}
}' localhost:50051 rag.orchestrator.v1.OrchestratorService/PlanTurn
```

```json
{
  "policyVersion": "2026-12-17.1",
  "scopeVersion": "2026-12-17.1",
  "faqVersion": "2026-12-17.1",
  "turn": {"handoff": {"reasons": ["needs_human"], "priority": "PRIORITY_NORMAL", "queue": "billing"}},
  "parts": [
    {"question": {"questionId": "q1", "query": "When is support open?", "label": "QUERY_LABEL_KNOWLEDGE_QUESTION",
                  "topic": "support", "language": "en", "faqId": "7d1c2c9e-4f0a-4d5e-9a57-1f0b6c3e8a21",
                  "faqQuestion": "What are your support hours?"},
     "decision": {"questionId": "q1", "action": "ACTION_ANSWER_FAQ", "tier": "TIER_REASONED", "topic": "support",
                  "reasons": ["reasoned.faq_fits"], "faqId": "7d1c2c9e-4f0a-4d5e-9a57-1f0b6c3e8a21"}},
    {"question": {"questionId": "q2", "query": "Is the Pro plan cheaper than the Team plan per user?",
                  "label": "QUERY_LABEL_KNOWLEDGE_QUESTION", "topic": "plans_and_pricing", "language": "en"},
     "decision": {"questionId": "q2", "action": "ACTION_SEARCH", "tier": "TIER_REASONED", "topic": "plans_and_pricing",
                  "reasons": ["reasoned.answerable"], "plan": "PLAN_COMPARE",
                  "searchQueries": ["Pro plan price per user", "Team plan price per user"]}},
    {"question": {"questionId": "q3", "query": "I was charged twice last month.",
                  "label": "QUERY_LABEL_NEEDS_HUMAN", "topic": "billing", "language": "en"},
     "decision": {"questionId": "q3", "action": "ACTION_HANDOFF", "tier": "TIER_RULES", "topic": "billing",
                  "reasons": ["label.needs_human"],
                  "handoff": {"reasons": ["needs_human"], "priority": "PRIORITY_NORMAL", "queue": "billing"}}}
  ],
  "modelId": "anthropic.claude-haiku-5-5",
  "promptVersion": "orchestrator-2026-12-20.1"
}
```

What ms-chatbot does with each action is the same as for ms-routing (see [ms-routing's action table](../ms-routing/README.md#contract)). When `turn.hold_answers` is true, it answers nothing in the turn.

## How a turn is planned

```mermaid
flowchart TD
    M[masked message] --> P{Emergency stop phrase,<br/>or a hard handoff phrase<br/>of a kind that holds the turn?}
    P -- yes --> E[one part, the whole message:<br/>STOPPED or HANDOFF, tier RULES<br/>no model call]
    P -- no --> C[Claude Haiku 5.5, one call:<br/>split, label, propose]
    C -- failed, declined, timed out,<br/>nothing usable --> D[one part, the whole message:<br/>HANDOFF planner_unavailable<br/>tier DEGRADED]
    C -- questions --> Q[code checks each question:<br/>topic in scope, FAQ id known,<br/>FAQ only on a knowledge_question]
    Q --> R[the policy's rules per question:<br/>stop and hard handoff are final;<br/>otherwise the rules are a floor]
    R --> K[the model's proposal, checked:<br/>strong signal hands off,<br/>missing detail clarifies,<br/>no FAQ id means search]
    K --> T[turn merge: one handoff,<br/>hold on complaint, incident, legal risk]
    E --> T
    D --> T
```

1. **Before the model, on the whole message.** An emergency-stop phrase stops the turn. A hard handoff phrase of a kind that holds every answer (incident, legal risk) hands the turn off. Neither needs the model, so it is not called. For other hard phrases (a person asked for, say), the model still splits the message, because the other questions are still answered.
2. **One model call.** Claude Haiku 5.5 on Bedrock, `effort: medium`, `thinking: {type: adaptive, display: summarized}`, one static strict tool `submit_turn_plan` with `tool_choice: auto`. It returns at most `MAX_QUESTIONS` questions. Each has the query, label, topic, FAQ id (`F003`, from the prompt), language, action, reason, signals with quotes, plan and search queries. The reasoning summary goes to the logs with the `interaction_id`, never to the caller.
3. **Code checks every value.** An unknown topic becomes `other`. An unknown FAQ id, or one on a label other than `knowledge_question`, is dropped. A known one is mapped to the entry's UUID, and its question (never its answer) is returned. Empty and duplicate questions are dropped.
4. **The policy's rules run on each question.** They are ms-routing's tier 1, on the model's labels: an emergency stop or a hard handoff (`needs_human`, a hard phrase) is final, whatever the model proposed. Otherwise the model's proposal goes through ms-routing's tier-2 checks:
   - A strong handoff signal hands off. A quote that is not in the message keeps its signal, with `quote_verified: false`.
   - A strong `missing_detail` turns a search or FAQ answer into a clarifying question. The clarify limit applies.
   - `ANSWER_FAQ` without an accepted FAQ id becomes `SEARCH`.
   - The model cannot return `STOPPED`.
5. **The rules are a floor.** When the rules alone would refuse, clarify or hand off and the model proposes something closer to an answer, the rules' decision stands, with the reason `rules.floor`. For example, a refused topic is never searched. The model can make a decision stricter, never looser.
6. **The turn.** The same merge as ms-routing: one handoff for the turn with the reasons combined, the highest priority and the queue of the first handoff's topic. Answers are held on a strong complaint, incident or legal risk.

When the model fails, declines, runs out of tokens or times out (`PLANNER_TIMEOUT_SECONDS`), or returns no usable question, nothing is guessed. The turn is one part, handed off with the reason `planner_unavailable`, tier `DEGRADED` and `degraded: true`. ms-routing keeps its rules' decision in that case, but ms-orchestrator has no rule-made split of the message to fall back to.

## Trade-offs against the split path

- **Latency:** the split path can answer a simple message from the rules, with no reasoning call, and start a speculative search after translation. ms-orchestrator always makes one reasoning call (except for a stop or a held handoff), so it may be slower on simple messages and faster on hard ones (one call instead of two).
- **Accuracy:** the model sees the whole message while it splits and decides, so a question is never cut off from the context that changes its route. The split path's router sees the questions the translator chose.
- **Failure:** the split path degrades to its rules; ms-orchestrator hands the turn to a person.
- **Prompt:** one longer cached system prompt (scope, FAQ, labels, actions) instead of two.

Run both on the golden set before switching the default.

## Policy, scope and FAQ

- The rules are ms-routing's: [`config/policy.yaml`](../config/policy.yaml) (AppConfig profile `routing-policy`). `label_actions` must name every label of [`src/domains/labels.py`](src/domains/labels.py), or the policy does not load.
- The topics are [`config/scope.yaml`](../config/scope.yaml) (profile `assistant-scope`), with the examples that steer the labels.
- The FAQ questions come from [`config/faq.yaml`](../config/faq.yaml), the same file as ms-query-translator's. Expired entries are left out. The answers stay with ms-retriever.
- All three are reloaded every `CONFIG_REFRESH_SECONDS`. When a reload fails, the last good version stays in force.
- Without a policy or a scope the service does not start, and `PlanTurn` fails with `UNAVAILABLE`. ms-chatbot then offers a person. Without an FAQ it still plans, and every knowledge question is searched.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Bedrock and AppConfig Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `POLICY_SOURCE`, `POLICY_FILE` | `file`, `config/policy.yaml` | Where the policy comes from |
| `SCOPE_SOURCE`, `SCOPE_FILE` | `file`, `config/scope.yaml` | Where the scope comes from |
| `FAQ_SOURCE`, `FAQ_FILE` | `file`, `config/faq.yaml` | Where the FAQ comes from (a database later) |
| `APPCONFIG_APPLICATION`, `APPCONFIG_ENVIRONMENT` | `rag`, `dev` | AppConfig identifiers |
| `POLICY_PROFILE`, `SCOPE_PROFILE` | `routing-policy`, `assistant-scope` | AppConfig profiles |
| `CONFIG_REFRESH_SECONDS` | `60` | How often the policy, scope and FAQ are reloaded |
| `PLANNER_MODEL_ID` | `anthropic.claude-haiku-5-5` | The model |
| `PLANNER_EFFORT` | `medium` | `output_config.effort` |
| `PLANNER_THINKING_DISPLAY` | `summarized` | `summarized` or `omitted` |
| `PLANNER_MAX_TOKENS` | `8000` | Output limit per call, thinking included |
| `PLANNER_TIMEOUT_SECONDS` | `10` | Model call timeout; keep it under ms-chatbot's `ORCHESTRATOR_TIMEOUT_SECONDS` |
| `PLANNER_MAX_RETRIES` | `1` | SDK retries |
| `MAX_QUESTIONS` | `3` | Most questions returned for one message |
| `HISTORY_TURNS` | `6` | Recent turns shown to the model |

## Layout

```
server.py                      starts the gRPC server
src/
├── configs/settings.py
├── domains/                   labels, actions, signals, decisions; the policy; ms-routing's rules and checks;
│                              the steps around the model call (planning.py); the turn merge; the FAQ; the prompt
├── applications/              PlanTurn use case; PolicySource, ScopeSource, FaqSource and Planner ports; DTOs, errors
├── infrastructures/
│   ├── configs/               file and AppConfig loaders, parsers, the refreshing source
│   └── llms/                  Claude on Bedrock with adaptive thinking and the submit_turn_plan tool
└── presenters/grpc/           server, servicer, error mapping, metadata, health check
generated/                     gRPC code generated from protos/ (not committed)
tests/                         grpc/, unit/
```

`rules.py`, `reasoning.py`, `turn.py`, `policy.py` and `text.py` are copies of ms-routing's. Change them in both services, or move them into a shared package when a third service needs them.

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-orchestrator/Dockerfile -t ms-orchestrator .   # from the repository root
```

It runs on ECS Fargate behind ECS Service Connect as `orchestrator:50051`. The stack is `rag-orchestrator` in the CDK app under [`infra/`](../infra/README.md).
