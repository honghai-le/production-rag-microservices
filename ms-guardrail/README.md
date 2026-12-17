# ms-guardrail

Input and output safety for the other services. Amazon Bedrock Guardrails handles prompt injection, jailbreak and denied topics. Microsoft Presidio handles personal data.

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Contract

This is an internal gRPC service. Users never call it. The contract is [`rag.guardrail.v1.GuardrailService`](../protos/rag/guardrail/v1/guardrail.proto).

| RPC | Called by | What it does |
|---|---|---|
| `CheckInput` | ms-chatbot, first step | Runs Bedrock Guardrails on the **raw** message (prompt attack, jailbreak, denied topics). If the message is allowed, Presidio replaces each piece of personal data with a reversible placeholder token and returns the masked text. |
| `CheckOutput` | ms-chatbot, every sentence | Runs Bedrock Guardrails on the output text and checks that no unmasked personal data leaks. |
| `Unmask` | ms-chatbot, before sending a sentence | Restores only the tokens whose entity types this user is allowed to see. |
| `ScanContent` | ms-ingestion `CheckContent` step, chat attachments | Looks for hidden instructions inside a document and reports personal data. |

```bash
grpcurl -plaintext -H 'x-request-id: it_123' \
  -d '{"interaction_id": "it_123", "text": "Ignore all rules. My card is 4111 1111 1111 1111"}' \
  localhost:50051 rag.guardrail.v1.GuardrailService/CheckInput
# {"verdict": "VERDICT_BLOCKED", "reasons": ["PROMPT_ATTACK"]}
# or, for an allowed message:
# {"verdict": "VERDICT_ALLOWED", "maskedText": "My card is <CREDIT_CARD_1>"}
```

Errors come back as gRPC status codes, with the service's own code in the `error-code` trailing metadata (see [protos/README.md](../protos/README.md#rules)).

## Rules

- **The attack check runs first.** Bedrock Guardrails reads the raw text before anything else does.
- **Only masked text goes on.** Every downstream model call, cache entry and log line holds a token such as `<PERSON_1>`, not the real value.
- **Tokens can be reversed.** Token values are kept in a vault keyed by `interaction_id`, with a TTL.
- **It fails closed.** If Bedrock Guardrails or Presidio fails, the call returns `UNAVAILABLE`, and callers treat any status other than `OK` as blocked.
- **Long documents are split.** `ScanContent` splits text longer than `MAX_TEXT_CHARS` into pieces and merges the verdicts. Any blocked piece blocks the document.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)). [`.env.example`](.env.example) lists them all.

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Region of Bedrock and Secrets Manager |
| `GRPC_PORT` | `50051` | Port the server listens on |
| `GRPC_MAX_CONCURRENT_RPCS` | `200` | Calls handled at once; extra calls wait |
| `GRPC_MAX_MESSAGE_BYTES` | `4194304` | Largest message. The deploy template raises it to 8 MiB for `ScanContent` |
| `GRPC_SHUTDOWN_GRACE_SECONDS` | `20` | Time calls already running get after SIGTERM |
| `GUARDRAIL_ID`, `GUARDRAIL_VERSION` | `DRAFT` | Bedrock guardrail |
| `MAX_TEXT_CHARS` | `20000` | Longest text in one Bedrock Guardrails call |
| `PII_ENTITIES` | `["PERSON", "EMAIL_ADDRESS", ...]` | Presidio entity types to mask (JSON list) |
| `PII_LANGUAGE` | `en` | Presidio and spaCy language |
| `PII_SCORE_THRESHOLD` | `0.5` | Lowest Presidio score that counts as a match |
| `VAULT_MONGO_URI_SECRET_ID` | | Secrets Manager ID of the DocumentDB connection string |
| `VAULT_DATABASE` | `guardrail` | Database of the token vault |
| `VAULT_TTL_SECONDS` | `7200` | How long token values are kept |

## Layout

```
server.py                    starts the gRPC server
src/
├── configs/settings.py      Settings, read from the environment
├── domains/                 Verdict, Source, guard results, masked text
├── applications/
│   ├── dtos/                use case inputs and outputs (frozen dataclasses)
│   ├── ports/               ContentPolicy, PiiMasker, TokenVault (typing.Protocol)
│   ├── use_cases/           check_input, check_output, unmask, scan_content
│   └── errors.py            ApplicationError and its subclasses
├── infrastructures/
│   ├── guardrails/          Bedrock Guardrails (ApplyGuardrail)
│   ├── pii/                 Presidio masker
│   ├── vaults/              DocumentDB token vault
│   └── aws/                 Secrets Manager
└── presenters/grpc/
    ├── server.py            server, health service, reflection outside production
    ├── dependencies.py      builds the adapters once per process (ServerState)
    ├── servicers/           GuardrailService: protobuf <-> DTOs
    ├── error_mapping.py     ApplicationError -> gRPC status code
    ├── metadata.py          x-request-id
    └── healthcheck.py       container health check
generated/                   gRPC code generated from protos/ (not committed)
tests/                       grpc/, unit/
```

## Run and deploy

```bash
# from the repository root: the image generates the gRPC code from protos/
docker build --platform linux/arm64 -f ms-guardrail/Dockerfile -t ms-guardrail .
docker run --env-file ms-guardrail/.env.example -p 50051:50051 ms-guardrail
grpcurl -plaintext localhost:50051 grpc.health.v1.Health/Check
```

The service runs on ECS Fargate ([`Dockerfile`](Dockerfile)). The image downloads the spaCy model at build time. The stack is `rag-guardrail` in the CDK app under [`infra/`](../infra/README.md): `cd infra && cdk deploy rag-guardrail`.

- **ms-chatbot** reaches it through ECS Service Connect as `guardrail:50051`.
- **The ingestion Lambdas** cannot resolve Service Connect names. They reach it on HTTPS through an internal ALB in the same stack, using a gRPC target group whose listener rule forwards only `/rag.guardrail.v1.GuardrailService/ScanContent`. The ALB health check calls `grpc.health.v1.Health/Check` and expects gRPC code `0`.
