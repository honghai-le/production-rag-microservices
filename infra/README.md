# infra

One AWS CDK v2 app (Python) deploys every service of this repository. There is one stack per service and a shared `rag-platform` stack. It replaces the per-service SAM templates: the services keep their code, Dockerfiles and settings, and this app holds how they run on AWS.

## Stacks

`cdk deploy` takes the construct ID. The CloudFormation stack name adds the stage: `rag-routing` deploys as `rag-dev-routing`.

| Stack | What it holds | Needs |
|---|---|---|
| `rag-platform` | VPC (or an existing one), ECS cluster with the Service Connect namespace, public HTTPS ALB, the ms-chatbot and ms-ingestion security groups, raw and derived buckets, case event bus, AppConfig application with the `routing-policy` and `assistant-scope` profiles | |
| `rag-parser` | ms-parser Lambda (container image, x86-64 for LibreOffice) | platform |
| `rag-ocr` | ms-ocr Lambda (zip, arm64), reserved concurrency 20 | platform |
| `rag-chunking` | ms-chunking Lambda (zip, arm64) | platform |
| `rag-embedder` | ms-embedder Lambda (zip, arm64), DynamoDB embedding cache | platform |
| `rag-guardrail` | ms-guardrail on Fargate as `guardrail:50051`, internal ALB that forwards only `ScanContent` | platform |
| `rag-ingestion` | upload API (HTTP API + JWT authorizer), landing and quarantine buckets, GuardDuty malware scan, the ingestion steps, state machine, event bus, failure alarm | platform, parser, ocr, chunking, embedder, guardrail |
| `rag-query-translator` | ms-query-translator on Fargate as `query-translator:50051` | platform |
| `rag-routing` | ms-routing on Fargate as `routing:50051` | platform |
| `rag-retriever` | ms-retriever twice from one image: gRPC as `retriever:50051`, and MCP behind its own HTTPS ALB | platform, embedder |
| `rag-validator` | ms-validator on Fargate as `validator:50051`, review queue, nightly `score-sample` task | platform |
| `rag-chatbot` | ms-chatbot on Fargate, a route on the public ALB, Service Connect client of the five gRPC services | platform |

Why the public ALB is in `rag-platform`: CDK writes the ALB-to-task security group rules into the stack that owns the tasks' security group. The ms-chatbot security group must be in `rag-platform`, because the gRPC stacks open their ports to it before `rag-chatbot` exists. So the ALB lives next to it, and `rag-chatbot` adds only a target group and a listener rule.

Every Fargate service runs on arm64 with two tasks to start, CPU scaling, and a deployment circuit breaker with rollback. Its health check is the image's own check (`python -m src.presenters.grpc.healthcheck` for gRPC). Logs go to `/rag/<stage>/<service>`, and Lambda logs to `/aws/lambda/<stage>-<service>`.

## Before the first deploy

- Node.js and the CDK CLI: `npm install -g aws-cdk`.
- Python 3.13 and Docker. Docker builds the images and the Lambda zips; arm64 builds on an x86-64 machine need emulation, which Docker Desktop includes.
- `cdk bootstrap` once per account and Region.
- These are created outside this app. Their names and ARNs come in as context:
  - an ACM certificate for the HTTPS listeners;
  - the DocumentDB cluster;
  - the OpenSearch domain (in the VPC; allow the retriever and ingestion security groups on it);
  - the Bedrock guardrail;
  - the identity provider;
  - DNS records for the public ALB, the MCP ALB and the guardrail scan name.
- Secrets Manager secrets, one JSON object with a `uri` field each:

| Secret | Read by |
|---|---|
| `rag/<stage>/chatbot/docdb` | ms-chatbot |
| `rag/<stage>/guardrail/vault` | ms-guardrail (token vault) |
| `rag/<stage>/ingestion/docdb` | ms-ingestion |

## Context

Nothing account-specific is committed: this repository is public. Put the values in `infra/cdk.context.json` (git-ignored) or pass them with `-c key=value`. A missing value deploys as `replace-me`, and synth prints a warning for each one.

| Key | Default | Used for |
|---|---|---|
| `stage` | `dev` | `dev`, `stg` or `prod`; names, sizes, `ENVIRONMENT` of every service |
| `vpc_id` | | An existing VPC instead of a new one (needs the account and Region set) |
| `certificate_arn` | | HTTPS listeners: public ALB, guardrail scan ALB, MCP ALB |
| `web_app_origin` | | CORS of ms-chatbot |
| `admin_ui_origin` | | CORS of the ingestion API and the landing bucket |
| `jwt_issuer`, `jwt_jwks_url` | | User tokens (ms-chatbot, ingestion API) |
| `jwt_audience` | `rag-chatbot` | |
| `opensearch_domain_arn`, `opensearch_host` | | ms-retriever (read), ms-ingestion (write) |
| `guardrail_id` | | Bedrock guardrail of ms-guardrail |
| `guardrail_version` | `1` | |
| `guardrail_scan_host` | | Name on the certificate that points at the guardrail scan ALB; `GUARDRAIL_TARGET` of ms-ingestion |
| `mcp_domain` | | Public name of the MCP endpoint; `MCP_RESOURCE_URL`, `MCP_ALLOWED_HOSTS` |
| `mcp_internet_facing` | `false` | Put the MCP ALB in public subnets |
| `mcp_issuer_url`, `mcp_jwks_url` | | OAuth authorization server of MCP clients |
| `mcp_audience` | `rag-knowledge-mcp` | |
| `embed_dimension` | `1024` | Cohere Embed 4 output size: 256, 512, 1024 or 1536. Must match the index mapping |

## Deploy

```bash
cd infra
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cdk synth                          # every stack, into cdk.out/
cdk diff rag-routing
cdk deploy rag-routing             # one service, and the stacks it needs
cdk deploy --all -c stage=stg      # everything, in dependency order
```

`cdk deploy rag-<service>` also deploys the stacks it needs, which is a no-op when they are unchanged. Add `--exclusively` to deploy that stack alone.

## How the code is built

- **Fargate images** build from the repository root with the service's Dockerfile, because `protos/` and `config/` are shared. The other service folders are left out of each build, so a change in one service does not rebuild the others.
- **Lambda zips** (ocr, chunking, embedder, ingestion) are built in the Lambda Python 3.13 image for arm64. The build installs `requirements.txt`, copies `handler.py` and `src/`, and, for ms-ingestion, generates the ms-guardrail client code from `protos/`.
- **ms-parser** is a Lambda container image from its own Dockerfile.
- **The ingestion state machine** is `ms-ingestion/statemachine/ingestion.asl.json`. The `${...FunctionArn}` placeholders are filled with the functions of this app, and each of them is granted to the state machine.
- **The AppConfig profiles** are deployed from `ms-routing/policy/policy.yaml` and `config/scope.yaml`. An edit made in AppConfig works without a new image, but the next `cdk deploy` puts the file back, so make lasting changes in the file.

## Layout

```
app.py                       the app: one stack per service, plus rag-platform
cdk.json                     how the CLI runs the app; default context (stage)
rag_infra/
├── config.py                deploy settings read from context
├── assets.py                container images and Lambda packages from this repository
├── components/
│   ├── fargate_app.py       one Fargate service (task, logs, scaling, circuit breaker)
│   ├── grpc_service.py      a gRPC server on Service Connect, reachable from ms-chatbot only
│   ├── python_lambda.py     one Lambda function (zip on arm64, or a container image)
│   └── permissions.py       IAM statements shared by several stacks
└── stacks/                  platform and one module per service
tests/                       stack tests (aws_cdk.assertions)
```
