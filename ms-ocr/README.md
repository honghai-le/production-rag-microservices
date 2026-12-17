# ms-ocr

OCR with Claude vision on Amazon Bedrock, on AWS Lambda. Images, scanned PDFs and PDF pages without a usable text layer become Markdown blocks of the [canonical document](../docs/contracts/canonical-document.schema.json): text in reading order, tables as Markdown tables, charts and diagrams described.

It follows the same layout as the earlier standalone OCR Lambda project (loaders, Claude vision model, Textract fallback), with two changes: Claude runs on **Bedrock** (IAM, no API key), and it returns canonical-document blocks instead of a Markdown file.

> **Template:** structure, contract and configuration only. Nothing is implemented yet.

## Contract

Invoked by the ms-ingestion workflow. Large results go to S3, never through the state machine (256 KB limit).

**Transport:** a Lambda function invoked with a JSON event (`lambda:invoke`). There is no HTTP or gRPC server: Step Functions calls it directly. Errors leave the function as exceptions, and Step Functions retries or catches them by class name (`VisionModelError` is retried; `UnsupportedFileTypeError` and `DocumentTooLargeError` go to `MarkFailed`).

```json
// input
{
  "document_id": "doc_123",
  "document_version": "sha256:...",
  "source": {"bucket": "rag-dev-raw", "key": "doc_123/v1/scan.pdf"},
  "pages": [3, 7],
  "output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/ocr.json"}
}

// output
{"output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/ocr.json"}, "pages": 2, "method": "claude",
 "model": "anthropic.claude-opus-5-5", "prompt_version": "ocr-2026-12-16.1"}
```

`pages` holds 1-based page numbers and is optional. ms-parser's `pages_for_ocr` sends only the pages it could not read; leave it out to OCR the whole file. `method` is `mixed` when some pages fell back to Textract. The output file holds `pages` and `blocks` in the canonical-document shape, ready for ms-ingestion to merge.

## How it works

1. **Load**: images are normalized (orientation, size limit); PDF pages are rendered to PNG at 200 DPI with pypdfium2.
2. **Read**: one Claude call per page with the page image and the OCR prompt (`AnthropicBedrockMantle`, sync). Up to `PAGE_CONCURRENCY` pages run at once in a thread pool.
3. **Fallback**: when Claude fails (throttling after retries, outage, refusal), Amazon Textract reads the page, and the page is marked with lower confidence.
4. **Write**: blocks with page numbers and confidence go to the output key.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `AWS_REGION` | `us-east-1` | Region of S3, Bedrock and Textract |
| `OCR_MODEL_ID` | `anthropic.claude-opus-5-5` | Bedrock model ID |
| `OCR_EFFORT` | `medium` | `output_config.effort`; higher can help dense diagrams |
| `OCR_MAX_TOKENS` | `8192` | Output limit per page |
| `OCR_TIMEOUT_SECONDS` | `120` | Timeout of one Bedrock call |
| `MAX_RETRIES` | `3` | SDK retries on throttling and 5xx |
| `RENDER_DPI` | `200` | PDF page rendering |
| `PAGE_CONCURRENCY` | `4` | Pages read at the same time |
| `OCR_FALLBACK` | `textract` | `textract` or `none` |
| `MAX_PAGES` | `200` | Larger files are rejected |

## Layout

```
handler.py                   Lambda entry point: handler = create_handler()
src/
├── configs/settings.py      Settings, read from the environment
├── domains/                 page images, OCR pages, Markdown blocks, file types, the OCR prompt
├── applications/            process_file use case (with the fallback), ports, DTOs, errors
├── infrastructures/
│   ├── llms/                Claude vision model on Bedrock
│   ├── loaders/             PDF page renderer (pypdfium2), image loader
│   ├── ocr/                 Textract fallback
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

The stack is `rag-ocr` in the CDK app under [`infra/`](../infra/README.md). It builds the zip in the Lambda Python 3.13 image for arm64 (`requirements.txt`, `handler.py`, `src/`), and the handler is `handler.handler`. Building in that image matters here, because pypdfium2 ships native wheels:

```bash
cd infra && cdk deploy rag-ocr
```
