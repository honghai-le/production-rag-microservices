# ms-chunking

Splits a [canonical document](../docs/contracts/canonical-document.schema.json) into retrieval [chunks](../docs/contracts/chunk.schema.json). One clear strategy per content type, all deterministic: the same document always gives the same chunks and the same chunk ids.

> **Template:** structure, contract and configuration only. Nothing is implemented yet.

## Strategy

| Content | Strategy |
|---|---|
| Text | Split by structure first (sections under each heading), then by tokens: `TARGET_TOKENS` with `OVERLAP_TOKENS` overlap, cut at sentence ends, never inside a sentence |
| Tables | Never cut a row. Tables up to `TARGET_TOKENS` stay whole; larger ones become row groups, each repeating the header rows |
| Spreadsheets | Per sheet, then row groups with the header, like tables |
| Figures | One chunk per figure: the image plus its caption and description (embedded as text + image) |
| Lists | Kept with the paragraph that introduces them |

Every chunk:

- starts from a **context header** (`Refund policy > Annual plans > Exceptions`), stored apart from the text and added in front of it when embedding, so a chunk is understandable alone;
- carries the metadata needed for filters and citations (document id and version, pages, section path, content type, tenant, access groups, validity dates);
- gets its id from a **content hash** (`sha256(document_id, content_type, text)`): when a document changes, only the changed chunks get new ids, and only those are re-embedded.

Optional **parent-child mode** (`PARENT_CHILD=true`): small chunks (around 200 tokens) are searched, and their parent section (up to `PARENT_MAX_TOKENS`) is what the answer model reads.

Why these numbers: the defaults are starting points. Before a new value is released, ms-validator scores it on the golden set (retrieval recall and answer faithfulness).

## Contract

Invoked by the ms-ingestion workflow.

**Transport:** a Lambda function invoked with a JSON event (`lambda:invoke`). There is no HTTP or gRPC server: Step Functions calls it directly. Errors leave the function as exceptions, and Step Functions retries or catches them by class name (`InvalidDocumentError` goes to `MarkFailed`).

```json
// input
{"document": {"bucket": "rag-dev-derived", "key": "doc_123/v1/canonical.json"},
 "output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/chunks.jsonl"}}

// output
{"output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/chunks.jsonl"}, "chunks": 42, "strategy_version": "chunking-2026-12-16.1"}
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `AWS_REGION` | `us-east-1` | Region of the S3 buckets |
| `TARGET_TOKENS` | `512` | Target chunk size |
| `OVERLAP_TOKENS` | `64` | Overlap between text chunks of the same section |
| `MIN_TOKENS` | `40` | Smaller pieces merge into their neighbour |
| `PARENT_CHILD` | `false` | Parent-child mode |
| `PARENT_MAX_TOKENS` | `2048` | Parent section size in parent-child mode |
| `STRATEGY_VERSION` | `chunking-2026-12-16.1` | Written into every chunk and logged with answers |

## Layout

```
handler.py                   Lambda entry point: handler = create_handler()
src/
├── configs/settings.py      Settings, read from the environment
├── domains/
│   ├── strategies/          text, table (also sheets), figure
│   ├── sections.py          sections from the canonical document's headings
│   ├── chunk_id.py          content hash
│   └── models.py            Chunk, ChunkingConfig, Section
├── applications/            chunk_document use case, ports (object storage, token counter), DTOs, errors
├── infrastructures/
│   ├── storages/            S3
│   └── tokenizers/          token counter (an estimate until a real tokenizer is chosen)
└── presenters/lambdas/
    ├── app.py               create_handler(): builds the use case once per container
    ├── dependencies.py      adapters, cached with lru_cache
    ├── handlers/            event -> use case -> result
    ├── models/              event and result bodies (pydantic)
    └── exception_handling.py  parse_event (bad event -> InvalidInputError), log_errors (re-raises)
tests/                       lambdas/, unit/
```

## Deploy

The stack is `rag-chunking` in the CDK app under [`infra/`](../infra/README.md). It builds the zip in the Lambda Python 3.13 image for arm64 (`requirements.txt`, `handler.py`, `src/`), and the handler is `handler.handler`:

```bash
cd infra && cdk deploy rag-chunking
```
