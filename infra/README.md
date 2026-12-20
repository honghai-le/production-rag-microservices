# infra

One AWS CDK v2 app (Python) deploys every service of this repository. There is one stack per service and a shared `rag-platform` stack. It replaces the per-service SAM templates: the services keep their code, Dockerfiles and settings, and this app holds how they run on AWS.

## Stacks

`cdk deploy` takes the construct ID. The CloudFormation stack name adds the stage: `rag-routing` deploys as `rag-dev-routing`.

| Stack | What it holds | Needs |
|---|---|---|
| `rag-platform` | VPC (or an existing one), ECS cluster with the Service Connect namespace, public HTTPS ALB, the ms-chatbot and ms-ingestion security groups, raw and derived buckets, case event bus, AppConfig application with the `routing-policy`, `assistant-scope` and `browser-sites` profiles and the `feature-flags` feature-flag profile | |
| `rag-parser` | ms-parser Lambda (container image, x86-64 for LibreOffice) | platform |
| `rag-ocr` | ms-ocr Lambda (zip, arm64), reserved concurrency 20 | platform |
| `rag-chunking` | ms-chunking Lambda (zip, arm64) | platform |
| `rag-embedder` | ms-embedder Lambda (zip, arm64), DynamoDB embedding cache | platform |
| `rag-guardrail` | ms-guardrail on Fargate as `guardrail:50051`, internal ALB that forwards only `ScanContent` | platform |
| `rag-ingestion` | upload API (HTTP API + JWT authorizer), landing and quarantine buckets, GuardDuty malware scan, the ingestion steps, state machine, event bus, failure alarm | platform, parser, ocr, chunking, embedder, guardrail |
| `rag-query-translator` | ms-query-translator on Fargate as `query-translator:50051` | platform |
| `rag-routing` | ms-routing on Fargate as `routing:50051` | platform |
| `rag-orchestrator` | ms-orchestrator on Fargate as `orchestrator:50051`: translation and routing in one step (Claude Sonnet 5.5 in a tool loop by default), used when `planner_mode` is `orchestrator` | platform |
| `rag-retriever` | ms-retriever twice from one image: gRPC as `retriever:50051` (open to ms-chatbot and ms-orchestrator), and MCP behind its own HTTPS ALB | platform, embedder, orchestrator |
| `rag-validator` | ms-validator on Fargate as `validator:50051`, review queue, nightly `score-sample` task | platform |
| `rag-chatbot` | ms-chatbot on Fargate, a route on the public ALB, Service Connect client of the gRPC services | platform |
| `rag-site-interaction` | ms-site-interaction-mcp on Fargate behind its own HTTPS ALB; an AgentCore custom browser in a VPC of its own, with a DNS Firewall that answers only the names of `config/sites.yaml`; the sessions table; the secret that seals approvals | platform |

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
  - DNS records for the public ALB, both MCP ALBs and the guardrail scan name.
- Secrets Manager secrets, one JSON object with a `uri` field each:

| Secret | Read by |
|---|---|
| `rag/<stage>/chatbot/docdb` | ms-chatbot |
| `rag/<stage>/guardrail/vault` | ms-guardrail (token vault) |
| `rag/<stage>/ingestion/docdb` | ms-ingestion |

`rag-site-interaction` creates its own secret, `rag/<stage>/site-interaction/request-state` (see [The browser](#the-browser)).

## Context

Nothing account-specific is committed: this repository is public. Put the values in `infra/cdk.context.json` (git-ignored) or pass them with `-c key=value`. A missing value deploys as `replace-me`, and synth prints a warning for each one.

| Key | Default | Used for |
|---|---|---|
| `stage` | `dev` | `dev`, `stg` or `prod`; names, sizes, `ENVIRONMENT` of every service |
| `vpc_id` | | An existing VPC instead of a new one (needs the account and Region set) |
| `certificate_arn` | | HTTPS listeners: public ALB, guardrail scan ALB, both MCP ALBs |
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
| `planner_mode` | `split` | How ms-chatbot plans a turn: `split` (ms-query-translator, then ms-routing) or `orchestrator` (ms-orchestrator). All three are deployed either way |
| `browser_mcp_domain` | | Name of the browser MCP endpoint; `MCP_BASE_URL`, `MCP_ALLOWED_HOSTS` |
| `browser_mcp_internet_facing` | `false` | Put the browser MCP ALB in public subnets |
| `browser_mcp_audience` | `site-interaction-mcp` | Expected `aud` of its tokens; same authorization server as `mcp_issuer_url` |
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

## The browser

`rag-site-interaction` keeps the browser apart from everything else:

- **Its own VPC** (`10.64.0.0/16`, outbound through NAT only). The browser cannot reach rag-platform's VPC or the databases.
- **A Route 53 Resolver DNS Firewall** on that VPC: the listed domains (with `*.domain` where `include_subdomains` is true) and `asset_domains` are allowed, every other name gets NXDOMAIN. The MCP server checks every URL too; this is the layer that holds if those checks are bypassed.
- **No recording**: a recording would keep what users type and see.
- **Sessions** are rows in `rag-<stage>-browser-sessions`, keyed by owner (`tenant#user`) and handle, with a TTL. They hold no page content.
- **IAM**: the task can start, get and stop sessions of this browser only. `ConnectBrowserAutomationStream` has no resource type, so that one statement is on `*`.

Not done yet (TODO in the stack):

- DNS names do not stop a page from fetching a raw IP address. An AWS Network Firewall on the NAT path, filtering by TLS SNI with the same list, closes that.
- The names the managed browser itself resolves in VPC mode are not known yet: check the Resolver query logs after the first deploy and add them to `asset_domains`.
- Enterprise policies (turn off autofill and the password manager) wait for the policy file format to be confirmed.
- A Lambda on the table's TTL deletes, to stop a browser whose record expired. Until then the browser stops at its own session timeout.

**Rotating the request-state key.** ECS reads the secret when a task starts. Set `previous` to the current value and `current` to a new 64-character value, then force a new deployment of the service. When no approval sealed with the old key is still waiting for an answer, clear `previous` and deploy again.

## How the code is built

- **Fargate images** build from the repository root with the service's Dockerfile, because `protos/` and `config/` are shared. The other service folders are left out of each build, so a change in one service does not rebuild the others.
- **Lambda zips** (ocr, chunking, embedder, ingestion) are built in the Lambda Python 3.13 image for arm64. The build installs `requirements.txt`, copies `handler.py` and `src/`, and, for ms-ingestion, generates the ms-guardrail client code from `protos/`.
- **ms-parser** is a Lambda container image from its own Dockerfile.
- **The ingestion state machine** is `ms-ingestion/statemachine/ingestion.asl.json`. The `${...FunctionArn}` placeholders are filled with the functions of this app, and each of them is granted to the state machine.
- **The AppConfig profiles** are deployed from `config/policy.yaml`, `config/scope.yaml` and `config/sites.yaml`. An edit made in AppConfig works without a new image, but the next `cdk deploy` puts the file back, so make lasting changes in the file.
- **The browser's DNS allowlist** is read from `config/sites.yaml` at synth time. A site added in AppConfig alone stays unreachable for the browser until the next deploy.
- **The feature flags** start from `config/feature-flags.json`, and unlike the other profiles they are meant to be switched in AppConfig. `orchestrator_agent_planner` picks ms-orchestrator's planner on every turn (on: the Sonnet agent, off: one Haiku call), with no image and no restart. A deploy leaves a switched flag alone unless the file changed, in which case it rolls the file's values out again. To switch it from the CLI, create a new hosted configuration version of `feature-flags` with the flag's new value, then start a deployment of it to the stage's environment.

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
