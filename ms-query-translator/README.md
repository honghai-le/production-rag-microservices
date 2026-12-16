# ms-query-translator

Turns one user message into a list of simple, standalone queries, each with a label from a fixed enum. It uses Claude Haiku 5.5 on Amazon Bedrock with tool calling.

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Contract

This is an internal gRPC service, called by ms-chatbot. The contract is [`rag.query_translator.v1.QueryTranslatorService/Translate`](../protos/rag/query_translator/v1/query_translator.proto).

```bash
# ms-guardrail has already masked the message
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "message": "What is the refund policy for annual plans, and can I talk to someone?",
  "history": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
}' localhost:50051 rag.query_translator.v1.QueryTranslatorService/Translate
```

```json
{
  "queries": [
    {"query": "What is the refund policy for annual plans?", "label": "QUERY_LABEL_KNOWLEDGE_QUESTION", "language": "en"},
    {"query": "The user wants to talk to a person.", "label": "QUERY_LABEL_NEEDS_HUMAN", "language": "en"}
  ],
  "model": "anthropic.claude-haiku-5-5",
  "promptVersion": "2026-12-16.1"
}
```

The labels are a draft, and they change together with ms-routing's policy. The enum is in two places: the proto's `QueryLabel` and the domain's [`src/domains/labels.py`](src/domains/labels.py). ms-chatbot passes the label to ms-routing as plain text (`knowledge_question`), so a new label never breaks routing: an unknown label goes to `clarify`.

## How it works

1. **Build the prompt.** The label definitions go in the system prompt. The last few turns and the message go in the user turn.
2. **Call Claude Haiku 5.5 with one strict tool, `submit_queries`.** Forced `tool_choice` is not accepted, so `tool_choice` stays `auto` and the prompt tells the model to always call the tool. `strict: true` keeps the tool input valid against the schema.
3. **Read the `tool_use` block.** Drop empty or duplicate queries, and keep at most `MAX_QUERIES`.
4. **Fall back if needed.** If the model fails, refuses or does not call the tool, return the message as one `unclear` query with `fallback_used: true`. Routing then asks a clarifying question instead of guessing.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Bedrock Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `TRANSLATOR_MODEL_ID` | `anthropic.claude-haiku-5-5` | Bedrock model ID |
| `TRANSLATOR_EFFORT` | `low` | `output_config.effort` |
| `TRANSLATOR_MAX_TOKENS` | `2048` | Output limit per call |
| `MAX_QUERIES` | `3` | Most queries returned for one message |
| `HISTORY_TURNS` | `6` | Turns of history sent to the model |
| `REQUEST_TIMEOUT_SECONDS` | `10` | Bedrock call timeout |
| `MAX_RETRIES` | `2` | SDK retries |

## Layout

```
server.py                    starts the gRPC server
src/
├── configs/settings.py
├── domains/                 QueryLabel, SimpleQuery, the translation prompt and tool schema
├── applications/            TranslateQuery use case, TranslationModel port, DTOs, errors
├── infrastructures/llms/    Claude on Bedrock (AsyncAnthropicBedrockMantle)
└── presenters/grpc/         server, servicer, error mapping, metadata, health check
generated/                   gRPC code generated from protos/ (not committed)
tests/                       grpc/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-query-translator/Dockerfile -t ms-query-translator .   # from the repository root
```

It runs on ECS Fargate behind ECS Service Connect as `query-translator:50051` ([`Dockerfile`](Dockerfile), [`template.yaml`](template.yaml)).
