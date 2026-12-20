# ms-orchestrator

Takes one complex user message and returns what ms-chatbot should do with it: the simple questions it holds, a decision for each (an action, a plan, search queries, an FAQ id, handoff reasons) and one decision for the turn. It does in one planning step what ms-query-translator and ms-routing do in two, and it decides by the same policy file, so the answer has the same shape as ms-routing's. Like ms-routing, it returns labels only. It never answers, writes text for the user or opens a case. With the agent strategy it may check the knowledge base before it decides, but it returns coverage verdicts and reason codes, never passages.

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
                  "reasons": ["reasoned.answerable", "probe.enough"], "plan": "PLAN_COMPARE",
                  "searchQueries": ["Pro plan price per user", "Team plan price per user"]}},
    {"question": {"questionId": "q3", "query": "I was charged twice last month.",
                  "label": "QUERY_LABEL_NEEDS_HUMAN", "topic": "billing", "language": "en"},
     "decision": {"questionId": "q3", "action": "ACTION_HANDOFF", "tier": "TIER_RULES", "topic": "billing",
                  "reasons": ["label.needs_human"],
                  "handoff": {"reasons": ["needs_human"], "priority": "PRIORITY_NORMAL", "queue": "billing"}}}
  ],
  "modelId": "anthropic.claude-sonnet-5-5",
  "promptVersion": "orchestrator-agent-2026-12-20.1"
}
```

What ms-chatbot does with each action is the same as for ms-routing (see [ms-routing's action table](../ms-routing/README.md#contract)). When `turn.hold_answers` is true, it answers nothing in the turn.

## Planner strategies

Two planners ship in the image, and both are built at startup. Each turn uses one of them: the AppConfig feature flag `orchestrator_agent_planner` picks it when deployed, and `PLANNER_STRATEGY` picks it locally (see [Switching between them](#switching-between-them)). Both return the same contract, run the same checks and rules after the model, and hand the turn to a person when the model fails.

| | `single` | `agent` (default) |
|---|---|---|
| Model | Claude Haiku 5.5 | Claude Sonnet 5.5, with Claude Opus 5.5 as the refusal fallback |
| Calls per turn | 1 | 1 to `AGENT_MAX_MODEL_CALLS` (3) |
| Tools | `submit_turn_plan` | `probe_knowledge`, then `submit_turn_plan` |
| What the model knows | The prompt: scope, FAQ questions, labels, actions | The prompt, plus whether the knowledge base covers its search queries for this user |
| Time budget | `PLANNER_TIMEOUT_SECONDS` (10 s) | `AGENT_DEADLINE_SECONDS` (25 s) for the whole loop |
| Prompt version | `orchestrator-…` | `orchestrator-agent-…` |
| Good for | Low latency and cost; a baseline on the golden set | Accuracy: a search with nothing to find is caught before ms-chatbot runs it, and the model can reword or clarify instead |

### The agent loop

1. Sonnet 5.5 gets the same prompt as the single strategy, plus a section on lookups, and two strict tools. `tool_choice` stays `auto`: Sonnet 5.5 rejects a forced tool choice, so the prompt steers it and code checks the result.
2. When the model calls `probe_knowledge` with search queries, ms-orchestrator calls ms-retriever `Retrieve` with this user's context and a small `top_n`. The model gets back, for each query, `enough`, `partial` or `none`, the best rerank score and up to three document titles. Passage text never reaches the model. Several lookups in one reply run in parallel.
3. Each reply but the last may look things up. After the second-to-last reply, or when less than `AGENT_SUBMIT_RESERVE_SECONDS` is left, a mid-conversation system message tells the model to submit; later lookups get an error result instead of running. A reply without any tool call gets one reminder. `PROBE_MAX_CALLS` limits lookups for the turn.
4. A lookup that fails (ms-retriever down, a timeout) goes back to the model as an error result, and it plans without it. It does not fail the turn.
5. The conversation is append-only: each reply goes back unchanged, thinking blocks included, which preserved thinking requires.
6. A refused call is retried on Claude Opus 5.5 by the SDK's client-side `BetaRefusalFallbackMiddleware` (Bedrock has no server-side fallbacks), and the rest of the turn stays on Opus 5.5. Claude Sonnet 5 can't be the fallback, because it rejects the mid-conversation system message. Set `AGENT_FALLBACK_MODEL_ID` empty to hand refused turns off instead.
7. After the plan is checked, each search decision gets the coverage of its own queries as a reason code: `probe.enough`, `probe.partial` or `probe.none` (the worst of them). A lookup never changes the action. The rules' floor still applies, so a refused topic is never searched, whatever a lookup found.

### What the agent strategy fixes

The single planner decides blind about the knowledge base. It knows the scope, the FAQ questions, the labels and the rules, but not what the documents say or which of them this user may read. So it proposes `SEARCH` with queries it hopes will match. Only when ms-chatbot runs the search, after the plan is final, does anyone learn there was nothing to find. Then the user gets a "could not find it" answer after a full turn, or an answer built on weak passages.

| Case | `single` | `agent` |
|---|---|---|
| In scope, but no document covers it (or none this user may read) | Plans `SEARCH`; the answer step finds nothing | Sees `none` first; can ask a clarifying question or propose a handoff instead |
| The user's words differ from the documents' words | Searches with the user's words | Sees `partial`, rewords the queries and checks again in the same turn |
| A comparison where only one side is covered | Searches both and answers half | Sees the coverage per query; the decision carries `probe.partial` |
| ms-chatbot has to judge how far to trust a search | Has only the plan | Has `probe.enough`, `probe.partial` or `probe.none` on each search decision |

What it does not change: the contract, the rules (still a floor the model can't go below), the FAQ path, and the handoff when planning fails. The model may choose another action after a lookup, but code never changes an action because of one. The cost is latency and price per turn (see [Trade-offs](#trade-offs-against-the-split-path)), so keep `single` as the baseline and compare both on the golden set.

### Switching between them

| Where | Switch | When it takes effect |
|---|---|---|
| Local (Docker, tests) | `PLANNER_STRATEGY=single` or `agent` in `.env`, with `FEATURE_FLAGS_SOURCE=env` (the default) | At the next start |
| Deployed (ECS) | The feature flag `orchestrator_agent_planner` in the AppConfig profile `feature-flags`: on is `agent`, off is `single` | On the next turn, once the change has reached the task: AppConfig rolls it out with the linear strategy (25 % steps over about 4 minutes, then a 5-minute bake), and each task reloads flags every `CONFIG_REFRESH_SECONDS` |

- Switching needs no new image and no restart. Both planners and their Bedrock clients exist from startup. The channel to ms-retriever opens on the first lookup, so a task that only ever plans with `single` never connects to it.
- Flags are cached like the policy. One turn per `CONFIG_REFRESH_SECONDS` reloads them, and the turns that arrive meanwhile use the copy in hand.
- During a rollout, some tasks have the new value and some the old one, so the two strategies run side by side for a few minutes. That works as a small canary. To roll back, switch the flag back. While the rollout is still running, you can also stop the AppConfig deployment, which returns every task to the previous value.
- When the flag can't be read, `PLANNER_STRATEGY` applies (the stack sets it to `agent`). That covers AppConfig being unreachable at startup, a broken document and a missing flag. Once a version has loaded, a failed reload keeps the last good one.
- Each response says which planner ran (`modelId`, `promptVersion`), and so does the `orchestrator.reasoning` log line (`model_id`), so the two can be compared in production as well as on the golden set.
- The value in [`config/feature-flags.json`](../config/feature-flags.json) is only the starting value. Switch the flag in AppConfig, in the console or with the CLI. A deploy that changes the file rolls its value out again.

## How a turn is planned

```mermaid
flowchart TD
    M[masked message] --> P{Emergency stop phrase,<br/>or a hard handoff phrase<br/>of a kind that holds the turn?}
    P -- yes --> E[one part, the whole message:<br/>STOPPED or HANDOFF, tier RULES<br/>no model call]
    P -- no --> C[planner: Haiku in one call, or Sonnet<br/>in a loop that may check coverage first:<br/>split, label, propose]
    C -- failed, declined, timed out,<br/>nothing usable --> D[one part, the whole message:<br/>HANDOFF planner_unavailable<br/>tier DEGRADED]
    C -- questions --> Q[code checks each question:<br/>topic in scope, FAQ id known,<br/>FAQ only on a knowledge_question]
    Q --> R[the policy's rules per question:<br/>stop and hard handoff are final;<br/>otherwise the rules are a floor]
    R --> K[the model's proposal, checked:<br/>strong signal hands off,<br/>missing detail clarifies,<br/>no FAQ id means search]
    K --> T[turn merge: one handoff,<br/>hold on complaint, incident, legal risk]
    E --> T
    D --> T
```

1. **Before the model, on the whole message.** An emergency-stop phrase stops the turn. A hard handoff phrase of a kind that holds every answer (incident, legal risk) hands the turn off. Neither needs the model, so it is not called. For other hard phrases (a person asked for, say), the model still splits the message, because the other questions are still answered.
2. **The planner.** With `single`, one Claude Haiku 5.5 call; with `agent`, the loop above. Both use `effort: medium`, `thinking: {type: adaptive, display: summarized}` and the static strict tool `submit_turn_plan` with `tool_choice: auto`. It returns at most `MAX_QUESTIONS` questions. Each has the query, label, topic, FAQ id (`F003`, from the prompt), language, action, reason, signals with quotes, plan and search queries. The reasoning summary goes to the logs with the `interaction_id`, the number of model calls and the lookup verdicts, never to the caller.
3. **Code checks every value.** An unknown topic becomes `other`. An unknown FAQ id, or one on a label other than `knowledge_question`, is dropped. A known one is mapped to the entry's UUID, and its question (never its answer) is returned. Empty and duplicate questions are dropped.
4. **The policy's rules run on each question.** They are ms-routing's tier 1, on the model's labels: an emergency stop or a hard handoff (`needs_human`, a hard phrase) is final, whatever the model proposed. Otherwise the model's proposal goes through ms-routing's tier-2 checks:
   - A strong handoff signal hands off. A quote that is not in the message keeps its signal, with `quote_verified: false`.
   - A strong `missing_detail` turns a search or FAQ answer into a clarifying question. The clarify limit applies.
   - `ANSWER_FAQ` without an accepted FAQ id becomes `SEARCH`.
   - The model cannot return `STOPPED`.
5. **The rules are a floor.** When the rules alone would refuse, clarify or hand off and the model proposes something closer to an answer, the rules' decision stands, with the reason `rules.floor`. For example, a refused topic is never searched. The model can make a decision stricter, never looser.
6. **The turn.** The same merge as ms-routing: one handoff for the turn with the reasons combined, the highest priority and the queue of the first handoff's topic. Answers are held on a strong complaint, incident or legal risk.

When the model fails, declines (after the fallback), runs out of tokens or time (`PLANNER_TIMEOUT_SECONDS`, or `AGENT_DEADLINE_SECONDS` for the loop), never submits, or returns no usable question, nothing is guessed. The turn is one part, handed off with the reason `planner_unavailable`, tier `DEGRADED` and `degraded: true`. ms-routing keeps its rules' decision in that case, but ms-orchestrator has no rule-made split of the message to fall back to.

## Trade-offs against the split path

- **Latency:** the split path can answer a simple message from the rules, with no reasoning call, and start a speculative search after translation. ms-orchestrator always makes at least one reasoning call (except for a stop or a held handoff). With `single` it may be slower on simple messages and faster on hard ones (one call instead of two). With `agent`, a turn with lookups takes two or three Sonnet calls plus the lookups, several seconds more, which is why ms-chatbot waits 30 s.
- **Cost:** `agent` costs more per turn than `single` (Sonnet instead of Haiku, up to three calls, and a small search per lookup). The cached system prompt is read at the cache rate on every call of the loop.
- **Accuracy:** the model sees the whole message while it splits and decides, so a question is never cut off from the context that changes its route. The split path's router sees the questions the translator chose.
- **Failure:** the split path degrades to its rules; ms-orchestrator hands the turn to a person.
- **Prompt:** one longer cached system prompt (scope, FAQ, labels, actions) instead of two.

Run the split path and both strategies on the golden set, and compare accuracy per label and action, latency and cost, before you settle on a default.

## Policy, scope and FAQ

- The rules are ms-routing's: [`config/policy.yaml`](../config/policy.yaml) (AppConfig profile `routing-policy`). `label_actions` must name every label of [`src/domains/labels.py`](src/domains/labels.py), or the policy does not load.
- The topics are [`config/scope.yaml`](../config/scope.yaml) (profile `assistant-scope`), with the examples that steer the labels.
- The FAQ questions come from [`config/faq.yaml`](../config/faq.yaml), the same file as ms-query-translator's. Expired entries are left out. The answers stay with ms-retriever.
- All three are reloaded every `CONFIG_REFRESH_SECONDS`. When a reload fails, the last good version stays in force.
- The feature flags ([`config/feature-flags.json`](../config/feature-flags.json), profile `feature-flags`) are reloaded the same way, but they are optional: the service starts and plans without them.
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
| `CONFIG_REFRESH_SECONDS` | `60` | How often the policy, scope, FAQ and feature flags are reloaded |
| `FEATURE_FLAGS_SOURCE` | `env` | `env`: `PLANNER_STRATEGY` picks the planner. `appconfig`: the flag `orchestrator_agent_planner` picks it on every turn |
| `FEATURE_FLAGS_PROFILE` | `feature-flags` | AppConfig feature-flag profile |
| `PLANNER_STRATEGY` | `agent` | `single` (one Haiku call) or `agent` (Sonnet in a loop with lookups). The switch locally; with `FEATURE_FLAGS_SOURCE=appconfig`, the strategy used when the flag can't be read |
| `PLANNER_THINKING_DISPLAY` | `summarized` | `summarized` or `omitted` (both strategies) |
| `PLANNER_MAX_RETRIES` | `1` | SDK retries per model call (both strategies) |
| `PLANNER_MODEL_ID` | `anthropic.claude-haiku-5-5` | `single`: the model |
| `PLANNER_EFFORT` | `medium` | `single`: `output_config.effort` |
| `PLANNER_MAX_TOKENS` | `8000` | `single`: output limit per call, thinking included |
| `PLANNER_TIMEOUT_SECONDS` | `10` | `single`: model call timeout; keep it under ms-chatbot's `ORCHESTRATOR_TIMEOUT_SECONDS` |
| `AGENT_MODEL_ID` | `anthropic.claude-sonnet-5-5` | `agent`: the model |
| `AGENT_FALLBACK_MODEL_ID` | `anthropic.claude-opus-5-5` | `agent`: retries a refused call; empty turns the fallback off |
| `AGENT_EFFORT` | `medium` | `agent`: `output_config.effort` (`low` to `max`) |
| `AGENT_MAX_TOKENS` | `16000` | `agent`: output limit per call, thinking included |
| `AGENT_MAX_MODEL_CALLS` | `3` | `agent`: model calls per turn, at least 2 |
| `AGENT_CALL_TIMEOUT_SECONDS` | `15` | `agent`: timeout of one model call |
| `AGENT_DEADLINE_SECONDS` | `25` | `agent`: time for the whole loop; keep it under ms-chatbot's `ORCHESTRATOR_TIMEOUT_SECONDS` |
| `AGENT_SUBMIT_RESERVE_SECONDS` | `8` | `agent`: with less time left, the model is told to submit |
| `RETRIEVER_TARGET` | `retriever:50051` | `agent`: ms-retriever's gRPC address |
| `PROBE_TIMEOUT_SECONDS` | `3` | `agent`: timeout of one lookup |
| `PROBE_TOP_N` | `5` | `agent`: passages fetched per lookup (only their titles reach the model) |
| `PROBE_MAX_CALLS` | `4` | `agent`: lookups per turn |
| `MAX_QUESTIONS` | `3` | Most questions returned for one message |
| `HISTORY_TURNS` | `6` | Recent turns shown to the model |

## Layout

```
server.py                      starts the gRPC server
src/
├── configs/settings.py
├── domains/                   labels, actions, signals, decisions; the policy; ms-routing's rules and checks;
│                              the steps around the model call (planning.py); the turn merge; the FAQ; coverage
│                              verdicts (knowledge.py); feature flags and the planner strategy (flags.py); the prompts
├── applications/              PlanTurn use case and the turn's lookup tool (turn_tools.py); PolicySource,
│                              ScopeSource, FaqSource, FeatureFlagSource, Planner and KnowledgeProbe ports; DTOs,
│                              errors
├── infrastructures/
│   ├── configs/               file and AppConfig loaders, parsers (feature flags included), the refreshing source
│   ├── grpc_clients/          ms-retriever Retrieve, kept to coverage and titles
│   └── llms/                  Claude on Bedrock: one Haiku call (single), the Sonnet loop (agent)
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
