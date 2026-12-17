# ms-query-translator

Turns one user message into a list of simple, standalone queries. Each query gets a label from a fixed enum, a topic from the assistant's scope, a flag that says whether routing needs a closer look, and the id of the approved FAQ entry that answers it, if one does. It uses Claude Haiku 5.5 on Amazon Bedrock with one strict tool.

> **Template:** the structure, contract and configuration are in place. Parts of the logic are still `TODO`.

## Contract

This is an internal gRPC service, called by ms-chatbot. The contract is [`rag.query_translator.v1.QueryTranslatorService/Translate`](../protos/rag/query_translator/v1/query_translator.proto).

```bash
# ms-guardrail has already masked the message
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "message": "What are your support hours, and why was I charged twice this month?",
  "history": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
}' localhost:50051 rag.query_translator.v1.QueryTranslatorService/Translate
```

```json
{
  "queries": [
    {"query": "What are your support hours?", "label": "QUERY_LABEL_KNOWLEDGE_QUESTION", "topic": "support",
     "faqId": "7d1c2c9e-4f0a-4d5e-9a57-1f0b6c3e8a21", "faqQuestion": "What are your support hours?", "language": "en"},
    {"query": "Why was the user charged twice this month?", "label": "QUERY_LABEL_NEEDS_HUMAN", "topic": "billing",
     "needsReasoning": true, "reasoningHints": ["REASONING_HINT_SENSITIVE_TOPIC"], "language": "en"}
  ],
  "model": "anthropic.claude-haiku-5-5",
  "promptVersion": "2026-12-17.1",
  "scopeVersion": "2026-12-17.1",
  "faqVersion": "2026-12-17.1"
}
```

| Field | Meaning |
|---|---|
| `label` | What kind of request it is (table below). The enum is in the proto's `QueryLabel` and in [`src/domains/labels.py`](src/domains/labels.py). |
| `topic` | A topic id of [`config/scope.yaml`](../config/scope.yaml), covered or refused, or `other`. |
| `needs_reasoning`, `reasoning_hints` | The label and topic do not settle the route. ms-routing sends the query to its reasoning tier. |
| `faq_id`, `faq_question` | UUID and question of the [`config/faq.yaml`](../config/faq.yaml) entry that answers the whole query. Only on `knowledge_question`. ms-routing's reasoning tier reads the question to judge the fit. The answer text never passes through this service. |

| Label | Meaning |
|---|---|
| `knowledge_question` | The knowledge base or the FAQ can answer it |
| `about_attachment` | About a file the user attached |
| `chitchat` | Greeting, thanks, small talk |
| `out_of_scope` | Outside the scope, including a refused topic |
| `unclear` | The translator cannot tell what the user wants |
| `needs_human` | The user asks for a person, or only a person can act on it |

ms-chatbot passes the label to ms-routing as plain text (`knowledge_question`), so a new label never breaks routing: an unknown label goes to `clarify`.

## How it works

1. **Load the scope and the FAQ.** Both come through ports. The scope is the bundled `config/scope.yaml` or the AppConfig profile `assistant-scope`. The FAQ is the bundled `config/faq.yaml` for now and a database later. Each is reloaded every `CONFIG_REFRESH_SECONDS`, and the last good version stays in force when a reload fails.
2. **Build the system prompt.** [`render_prompt`](src/domains/prompts/render.py) fills `{{SCOPE}}`, `{{FAQ}}` and `{{MAX_QUERIES}}` by name. A placeholder without a value, or a value without a placeholder, fails at startup. The FAQ block lists each entry still valid today under a short id (`F001`, `F002`, ...) with its question and other wordings. The answers are never included. The prompt is the same for every user until the scope or the FAQ changes, so it is sent with `cache_control`.
3. **Call Claude Haiku 5.5 with one strict tool, `submit_queries`.** Topics and FAQ ids are enums in the tool schema, so the model can only return values that exist. Forced `tool_choice` is not accepted, so `tool_choice` stays `auto` and the prompt tells the model to always call the tool.
4. **Check every value in code.** Map the short FAQ id back to its UUID and drop an unknown one. Drop an FAQ id on a query that is not a `knowledge_question`. Turn an unknown topic into `other`. Set `needs_reasoning` when any hint is given. Drop empty and duplicate queries, and keep at most `MAX_QUERIES`.
5. **Fall back if needed.** If the model fails, refuses, runs out of tokens or does not call the tool, return the message as one `unclear` query with `needs_reasoning: true` and `fallback_used: true`. ms-routing's reasoning tier then looks at it; nothing is answered on a guess.

The FAQ in the prompt only decides *which* entry answers a query. ms-retriever serves the approved text by UUID, and checks the user's audience and the entry's expiry again. During a rollout the two services can briefly hold different FAQ versions: an id that ms-retriever does not know is a miss, and ms-chatbot searches instead.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Bedrock and AppConfig Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `TRANSLATOR_MODEL_ID` | `anthropic.claude-haiku-5-5` | Bedrock model ID |
| `TRANSLATOR_EFFORT` | `low` | `output_config.effort` |
| `TRANSLATOR_MAX_TOKENS` | `2048` | Output limit per call |
| `MAX_QUERIES` | `3` | Most queries returned for one message |
| `HISTORY_TURNS` | `6` | Turns of history sent to the model |
| `REQUEST_TIMEOUT_SECONDS` | `10` | Bedrock call timeout |
| `MAX_RETRIES` | `2` | SDK retries |
| `SCOPE_SOURCE` | `file` | `file` or `appconfig` |
| `SCOPE_FILE` | `config/scope.yaml` | Scope file when `SCOPE_SOURCE=file` |
| `APPCONFIG_APPLICATION`, `APPCONFIG_ENVIRONMENT`, `SCOPE_PROFILE` | `rag`, `dev`, `assistant-scope` | AppConfig identifiers |
| `FAQ_SOURCE` | `file` | Only `file` for now |
| `FAQ_FILE` | `config/faq.yaml` | FAQ file |
| `CONFIG_REFRESH_SECONDS` | `60` | How often the scope and the FAQ are reloaded |

## Layout

```
server.py                      starts the gRPC server
src/
├── configs/settings.py
├── domains/                   QueryLabel, ReasoningHint, Scope, FaqCatalog, the prompt and its renderer
├── applications/              TranslateQuery use case; TranslationModel, ScopeSource and FaqSource ports; DTOs, errors
├── infrastructures/
│   ├── configs/               file and AppConfig loaders, parsers, the refreshing source
│   └── llms/                  Claude on Bedrock (AsyncAnthropicBedrockMantle) and the submit_queries tool
└── presenters/grpc/           server, servicer, error mapping, metadata, health check
generated/                     gRPC code generated from protos/ (not committed)
tests/                         grpc/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-query-translator/Dockerfile -t ms-query-translator .   # from the repository root
```

It runs on ECS Fargate behind ECS Service Connect as `query-translator:50051`. The stack is `rag-query-translator` in the CDK app under [`infra/`](../infra/README.md).
