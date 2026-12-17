# ms-embedder

Embeds text and images into one vector space with Cohere Embed v4 on Amazon Bedrock. Used by both flows: ingestion embeds chunks, serving embeds queries.

> **Template:** structure, contract and configuration only. Nothing is implemented yet.

## Contract

One Lambda function, two request shapes, told apart by `input_type`.

**Transport:** a Lambda function invoked with a JSON event (`lambda:invoke`). There is no HTTP or gRPC server: ms-chatbot calls it with boto3 (`lambda:invoke`, synchronous) and Step Functions calls it in the workflow. Errors leave the function as exceptions, and Step Functions retries or catches them by class name (`EmbeddingModelError` is retried; ms-chatbot turns any error into a retryable `error` event).

**Queries** (ms-chatbot, synchronous, at most `MAX_QUERY_TEXTS` texts):

```json
// input
{"input_type": "search_query", "texts": ["What is the refund policy for annual plans?"]}
// output
{"vectors": [[0.012, -0.034, ...]], "model": "cohere.embed-v4:0", "dimension": 1024}
```

**Chunks** (ms-ingestion workflow, through S3):

```json
// input: the chunks JSONL written by ms-chunking
{"input_type": "search_document",
 "chunks": {"bucket": "rag-dev-derived", "key": "doc_123/v1/chunks.jsonl"},
 "output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/embeddings.jsonl"}}
// output
{"output": {...}, "embedded": 40, "from_cache": 2, "model": "cohere.embed-v4:0", "dimension": 1024}
```

Each output line is `{"chunk_id": "...", "vector": [...]}`.

## Rules

- **Same model and dimension on both sides.** Queries use `search_query`, chunks `search_document`; the model ID and `EMBED_DIMENSION` must match the index mapping. Changing either means a new index and a re-embed (the index alias makes the switch safe).
- **What is embedded:** `context_header + "\n\n" + text` for text and tables; for figures, the same text together with the image.
- **Batching:** text chunks go in batches of up to `BATCH_SIZE`; figures one by one.
- **Throttling:** exponential backoff with jitter, then the error goes back to Step Functions, which retries the step.
- **Cache by content hash:** chunk ids are content hashes, so a cache keyed by `model#dimension#chunk_id` skips chunks that did not change. Stored in DynamoDB with a TTL.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `AWS_REGION` | `us-east-1` | Region of Bedrock, S3 and DynamoDB |
| `EMBED_MODEL_ID` | `cohere.embed-v4:0` | Bedrock model ID |
| `EMBED_DIMENSION` | `1024` | Output dimension (must match the index) |
| `BATCH_SIZE` | `48` | Texts per request |
| `MAX_RETRIES` | `5` | botocore retries (adaptive mode) on throttling |
| `MAX_QUERY_TEXTS` | `8` | Most texts in one `search_query` request |
| `CACHE_TABLE` | | DynamoDB table; empty disables the cache |
| `CACHE_TTL_DAYS` | `90` | Cache entry lifetime |

## Layout

```
handler.py                   Lambda entry point: handler = create_handler()
src/
├── configs/settings.py      Settings, read from the environment
├── domains/                 EmbeddingInput, InputType, batching
├── applications/            embed_queries and embed_chunks use cases, ports, DTOs, errors
├── infrastructures/
│   ├── embeddings/          Cohere Embed v4 on Bedrock
│   ├── caches/              DynamoDB embedding cache
│   └── storages/            S3
└── presenters/lambdas/
    ├── app.py               create_handler(): builds the use case once per container
    ├── dependencies.py      adapters, cached with lru_cache
    ├── handlers/            event -> use case -> result
    ├── models/              event and result bodies (pydantic)
    └── exception_handling.py  parse_event (bad event -> InvalidInputError), log_errors (re-raises)
tests/                       lambdas/, unit/
```

## Deploy

The stack is `rag-embedder` in the CDK app under [`infra/`](../infra/README.md). It builds the zip in the Lambda Python 3.13 image for arm64 (`requirements.txt`, `handler.py`, `src/`), and the handler is `handler.handler`. The same stack holds the DynamoDB embedding cache, and `-c embed_dimension=...` sets `EMBED_DIMENSION`:

```bash
cd infra && cdk deploy rag-embedder
```
