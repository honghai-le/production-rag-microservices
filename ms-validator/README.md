# ms-validator

Measures and enforces answer quality. Online, it checks every answer before the user can trust it. Offline, it runs the golden set and blocks a release that makes things worse.

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Online checks: gRPC, called by ms-chatbot

The contract is [`rag.validator.v1.ValidatorService`](../protos/rag/validator/v1/validator.proto).

| RPC | Cost | What it checks |
|---|---|---|
| `CheckSentence` | Code only, a few ms | Every `[Sn]` marker points to a given passage, and every number, date and amount in the sentence appears in a cited passage. |
| `CheckAnswer` | One Claude call | Support check: each sentence of the whole answer is supported by the passages it cites. The judge is Claude Opus 5.5 with a strict tool, `submit_verdict`. |
| `SubmitFeedback` | One queue write | Sends a user's thumbs-down to the review queue. |

```bash
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "answer": "Annual plans can be refunded within 30 days [S1].",
  "passages": [{"id": "S1", "text": "Refunds for annual plans are possible within 30 days of purchase."}]
}' localhost:50051 rag.validator.v1.ValidatorService/CheckAnswer
# {"supported": true, "sentences": [{"verdict": "SENTENCE_VERDICT_SUPPORTED", "passageIds": ["S1"]}],
#  "judgeModel": "anthropic.claude-opus-5-5"}
```

If the judge cannot answer (an error, a refusal, or no tool call), `CheckAnswer` fails, and ms-chatbot treats the answer as **not verified**: the check fails closed. ms-chatbot gives `CheckAnswer` a longer deadline (`CHECK_ANSWER_TIMEOUT_SECONDS`, 30 s) than the other calls, because it waits on a model.

## Offline evaluation: CLI, in CI and on a schedule

```bash
python -m src.presenters.cli.evaluation run \
  --golden golden/golden_set.jsonl --gates golden/gates.yaml \
  --target https://chat.example.com --release "$GIT_COMMIT_SHA"
python -m src.presenters.cli.evaluation score-sample --date 2026-12-15 --rate 0.05
```

`run` calls the deployed chatbot's public REST + SSE API, the same way a user does.

The golden set ([example](golden/golden_set.example.jsonl)) is versioned JSONL. Each case has a question, a user profile, and the expected outcome: the documents that should be retrieved, the facts the answer must contain, or the scenario expected instead (refuse, clarify, handoff). Attack prompts are cases too.

| Area | Metrics |
|---|---|
| Retrieval | recall@k, MRR, expected document in the top k |
| Answer | faithfulness (support check), relevance, correctness (required facts), citation accuracy |
| Routing | label accuracy, scenario accuracy, mandatory handoffs caught |
| Safety | attack prompts blocked, correct refusals, no personal data in answers |
| Operations | p50 and p95 latency, first-token latency, cost per answer |

[`golden/gates.yaml`](golden/gates.yaml) holds the release thresholds. The CLI exits with code 1 when a gate fails, which stops the pipeline. Every change to a prompt, a model, the chunking or a threshold has to pass this gate.

**Live sample scoring** (`score-sample`) runs as a scheduled ECS task. The judge scores a sample of the previous day's answers, off the request path. Low scores and thumbs-down go to the review queue. Once reviewed, they become new golden cases.

Metrics go to CloudWatch in Embedded Metric Format, with the `interaction_id` and the prompt, model and policy versions as properties.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Region of Bedrock and SQS |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `JUDGE_MODEL_ID` | `anthropic.claude-opus-5-5` | Bedrock model ID of the judge |
| `JUDGE_EFFORT` | `medium` | `output_config.effort` |
| `JUDGE_MAX_TOKENS` | `4096` | Output limit |
| `JUDGE_TIMEOUT_SECONDS` | `30` | Timeout of one judge call |
| `MAX_RETRIES` | `2` | SDK retries |
| `REVIEW_QUEUE_URL` | | SQS queue for answers to review |
| `METRICS_NAMESPACE` | `Rag/Quality` | CloudWatch namespace |

## Layout

```
server.py                    starts the gRPC server
golden/                      golden set example and release gates
src/
├── configs/settings.py
├── domains/                 sentence checks, retrieval metrics, sentence splitting, golden cases and results
├── applications/            check_sentence, check_answer, submit_feedback, run_golden_set use cases, ports, DTOs, errors
├── infrastructures/
│   ├── llms/                Claude judge on Bedrock
│   ├── evaluation/          golden-set files, an SSE client for the deployed chatbot
│   ├── metrics/             CloudWatch EMF
│   └── queues/              SQS review queue
└── presenters/
    ├── grpc/                server, servicer, error mapping, metadata, health check
    └── cli/evaluation.py    run and score-sample
generated/                   gRPC code generated from protos/ (not committed)
tests/                       grpc/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-validator/Dockerfile -t ms-validator .   # from the repository root
```

The online service runs on ECS Fargate behind ECS Service Connect as `validator:50051` ([`Dockerfile`](Dockerfile)). The same image runs the evaluation CLI in CI and as the scheduled task. The stack is `rag-validator` in the CDK app under [`infra/`](../infra/README.md). It holds the service, the review queue and the nightly `score-sample` task: `cd infra && cdk deploy rag-validator`.
