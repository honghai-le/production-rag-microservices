# ms-ingestion

Turns uploaded files into searchable knowledge. It owns:

- the upload API;
- the handling of malware-scan results;
- the ingestion workflow and the state of every document version;
- the knowledge index mapping;
- the review step that makes content live.

> **Template:** the structure, contract and configuration are in place. The logic is still `TODO`.

## Transport

| Direction | Protocol |
|---|---|
| Admin UI → ms-ingestion | **REST** over HTTPS: API Gateway HTTP API with a JWT authorizer, then a Lambda function running FastAPI through Mangum |
| File bytes | Straight from the browser to S3 with a presigned `POST`. They never pass through the API |
| Workflow → steps | Step Functions invokes the Lambda functions (this service's steps, ms-parser, ms-ocr, ms-chunking, ms-embedder) with JSON events |
| `CheckContent` step → ms-guardrail | **gRPC** `ScanContent` through the internal ALB (Lambda cannot use ECS Service Connect) |
| Status changes → others | EventBridge events |

## REST API

The JWT authorizer checks the token. The routes then check the caller's role from the token's claims (`ROLES_CLAIM`) and scope everything to the caller's tenant (`TENANT_CLAIM`).

| Endpoint | Role | What it does |
|---|---|---|
| `POST /api/v1/uploads` | uploader | Registers a file (title, access groups, language, validity dates, optional `document_id` for a new version). Returns `201` with a presigned `POST` URL and its form fields. |
| `GET /api/v1/documents/{document_id}` | member | Returns the document's versions and their status. |
| `POST /api/v1/documents/{document_id}/versions/{version}/approve` | reviewer | Review passed: `staging` → `live`. The previous live version becomes `superseded`. Returns `204`. |
| `POST /api/v1/documents/{document_id}/versions/{version}/reject` | reviewer | Review failed: the chunks are deleted and the version becomes `rejected`. Returns `204`. |
| `DELETE /api/v1/documents/{document_id}` | reviewer | Removes the document from the index and marks it `deleted`. Files are kept per the retention policy. Returns `204`. |
| `GET /health` | none | Liveness. |

```json
// POST /api/v1/uploads
{"filename": "refund-policy.pdf", "title": "Refund policy", "access_groups": ["staff"]}

// 201
{"upload_id": "up_1", "document_id": "doc_123",
 "upload_url": "https://rag-dev-landing.s3.amazonaws.com/",
 "upload_fields": {"key": "up_1/refund-policy.pdf", "policy": "...", "x-amz-signature": "..."},
 "expires_in": 900}
```

The presigned `POST` policy has a `content-length-range` condition, so S3 itself refuses files over `MAX_UPLOAD_MB` (a presigned `PUT` cannot enforce a size). CORS is configured on the HTTP API and on the landing bucket, not in the app.

Errors share one JSON shape, `{"error": {"code", "message", "detail", "path", "request_id"}}`, mapped from the application errors:

| Status | Errors |
|---|---|
| `400`, `422` | invalid input, invalid request body |
| `401`, `403` | `authentication_failed`, `permission_denied` |
| `404` | `not_found` |
| `409` | `invalid_status_change`, `concurrent_update` |
| `503`, `502` | a dependency is unavailable, a model provider failed |

## Flow

1. `POST /api/v1/uploads` stores an upload record and returns a presigned `POST` for `s3://<landing>/<upload_id>/<filename>`.
2. GuardDuty Malware Protection for S3 scans the object and sends the result to EventBridge.
3. `handler.scan_result` handles the result:
   - **infected:** the file moves to the quarantine bucket, and the status becomes `rejected`;
   - **clean:** the file is copied to the raw bucket, and the workflow starts.
4. The [state machine](statemachine/ingestion.asl.json) runs:

| State | Done by | Result |
|---|---|---|
| RegisterVersion | `handler.register_version` | Content hash, duplicate check, S3 paths for every artifact. A duplicate ends here. |
| Parse, or Ocr | ms-parser for digital-native files, ms-ocr for images and scans | `parsed.json` or `ocr.json` |
| OcrPages | ms-ocr | OCR for only the pages the parser could not read |
| Normalize | `handler.normalize` | One canonical document in S3 |
| CheckContent | `handler.check_content` → ms-guardrail `ScanContent` (gRPC) | Hidden instructions or disallowed personal data stop the document here |
| Chunk | ms-chunking | `chunks.jsonl` |
| Embed | ms-embedder | `embeddings.jsonl` |
| Index | `handler.index_chunks` | Chunks in OpenSearch with status `staging`, filtered out of every chatbot search |
| MarkStaging | `handler.mark_staging` | Status `staging`, and a `document.staging` event for reviewers |
| MarkFailed | `handler.mark_failed` | Status `failed`, with the reason |

### Retries

Every task retries transient errors with backoff and jitter: Lambda throttling and service errors, `States.Timeout`, `DependencyUnavailableError`, `VisionModelError` and `EmbeddingModelError`. Step Functions matches an error by its class name, so the Lambda handlers let these exceptions propagate unchanged.

Every other error goes straight to `MarkFailed` (`Catch` on `States.ALL`), and so does a transient error once its retries run out. That covers errors caused by the file itself, such as `InvalidInputError`, `ContentRejectedError` and `UnsupportedFileTypeError`. Retrying these would not help.

### Calling ms-guardrail

`CheckContent` sends the document text in pieces of `SCAN_PIECE_CHARS` (200,000 characters, under the 8 MiB message limit). Each piece is one `ScanContent` call with a `GUARDRAIL_TIMEOUT_SECONDS` deadline. Any status other than `OK` fails the step, and Step Functions retries it.

## Document version states

| From | Allowed next |
|---|---|
| `received` | `scanning` |
| `scanning` | `processing`, `rejected` (infected) |
| `processing` | `staging`, `rejected` (content check failed), `failed` |
| `failed` | `processing` (a rerun) |
| `staging` | `live`, `rejected` |
| `live` | `superseded`, `deleted` |
| `superseded` | `deleted` |
| `rejected`, `deleted` | none |

The transitions are checked in code ([`src/domains/lifecycle.py`](src/domains/lifecycle.py)). Any other move is refused with `invalid_status_change`. Every status write is conditional on the status it read, so of two concurrent writers one gets `concurrent_update` instead of overwriting the other.

## Events (EventBridge, source `rag.ingestion`)

| Detail type | When | Who listens |
|---|---|---|
| `document.staging` | Ready for review | Reviewer notifications |
| `document.live` | Approved | ms-chatbot clears cached answers that cite the previous version |
| `document.superseded` | A newer version went live | Audit |
| `document.deleted` | Removed | ms-chatbot cache, audit |
| `document.failed` | The workflow failed | Operations alarm |

## Knowledge index

This service owns the OpenSearch mapping, [`index_mapping.json`](src/infrastructures/search/index_mapping.json). It writes through the alias `knowledge-write`, and serving reads the alias `knowledge-live`.

A change of embedding model or dimension creates a new index. The documents are re-embedded from the stored canonical documents and chunks, and then the alias is switched in one step.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `ROOT_PATH`, `API_PREFIX` | `""`, `/api/v1` | ASGI root path and route prefix |
| `AWS_REGION` | `us-east-1` | |
| `LANDING_BUCKET`, `QUARANTINE_BUCKET`, `RAW_BUCKET`, `DERIVED_BUCKET` | | S3 buckets (required) |
| `UPLOAD_URL_TTL_SECONDS` | `900` | Presigned upload lifetime |
| `MAX_UPLOAD_MB` | `100` | Upload size limit, enforced by the presigned `POST` policy |
| `STATE_MACHINE_ARN` | | The ingestion workflow (used by the scan-result function) |
| `EVENT_BUS_NAME` | `default` | Bus of the `document.*` events |
| `MONGO_URI_SECRET_ID`, `MONGO_DATABASE` | `ingestion` | DocumentDB connection string secret (required), database |
| `OPENSEARCH_HOST` | | OpenSearch domain endpoint, without `https://` |
| `OPENSEARCH_WRITE_ALIAS` | `knowledge-write` | Alias the index step writes through |
| `GUARDRAIL_TARGET` | | `host:443` of the internal ALB, for ms-guardrail `ScanContent` |
| `GUARDRAIL_TIMEOUT_SECONDS` | `60` | Deadline of one `ScanContent` call |
| `GRPC_MAX_MESSAGE_BYTES` | 8 MiB | Largest gRPC message |
| `SCAN_PIECE_CHARS` | `200000` | Size of each scanned piece of text |
| `TENANT_CLAIM`, `ROLES_CLAIM` | `tenant`, `roles` | JWT claims holding the caller's tenant and roles |
| `UPLOADER_ROLE`, `REVIEWER_ROLE` | `knowledge-uploader`, `knowledge-reviewer` | Roles allowed to upload, and to approve, reject or delete |

## Layout

```
server.py                    local run of the REST API (uvicorn)
api_handler.py               Lambda entry of the REST API: Mangum(create_app())
handler.py                   Lambda entries: scan_result and one per workflow step
statemachine/ingestion.asl.json
src/
├── configs/settings.py
├── domains/                 document models, status transitions, artifact paths, canonical document, index documents
├── applications/
│   ├── dtos/                uploads, workflow, documents
│   ├── ports/               object storage, document store, index writer, event publisher, workflow, content scanner
│   ├── use_cases/           create_upload, handle_scan_result, register_version, normalize_document,
│   │                        check_content, index_chunks, mark_staging, mark_failed,
│   │                        approve_version, reject_version, delete_document, get_document
│   └── errors.py
├── infrastructures/
│   ├── storages/            S3
│   ├── stores/              DocumentDB document store
│   ├── search/              OpenSearch index writer, index_mapping.json
│   ├── events/              EventBridge publisher
│   ├── workflows/           Step Functions
│   ├── grpc_clients/        channel to the internal ALB, ms-guardrail content scanner
│   └── aws/                 Secrets Manager
└── presenters/
    ├── clients.py           AWS and database clients, built once per Lambda container
    ├── apis/                FastAPI app: routes, models, dependencies (JWT claims, roles), exception handlers
    └── lambdas/             event models and handlers for the scan result and the workflow steps
generated/                   gRPC code generated from protos/ for local runs (not committed)
tests/                       api/, lambdas/, unit/
```

## Build and deploy

```bash
cd infra && cdk deploy rag-ingestion     # also deploys platform, parser, ocr, chunking, embedder and guardrail if they changed
```

The stack is `rag-ingestion` in the CDK app under [`infra/`](../infra/README.md). It holds the HTTP API, the landing and quarantine buckets with the malware scan, the Lambda functions, the state machine and the event bus. The raw and derived buckets are in `rag-platform`, because the processing Lambdas use them too.

Every function uses the same zip. CDK builds it in the Lambda Python 3.13 image for arm64. The zip holds `requirements.txt`, `handler.py`, `api_handler.py`, `src/` and the ms-guardrail client code generated from `protos/`. The state machine definition gets the ARNs of the ms-parser, ms-ocr, ms-chunking and ms-embedder functions from their stacks. `GUARDRAIL_TARGET` is `<guardrail_scan_host>:443`, a name on the certificate that points at ms-guardrail's internal ALB.

The Lambda functions run in the VPC, so they need VPC endpoints (or a NAT gateway) for S3, Secrets Manager, Step Functions and EventBridge.
