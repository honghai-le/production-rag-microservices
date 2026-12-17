# ms-parser

Reads digital-native files with simple, well-known libraries (no Docling) and writes a [canonical document](../docs/contracts/canonical-document.schema.json). Pages it cannot read reliably are listed for ms-ocr.

> **Template:** structure, contract and configuration only. Nothing is implemented yet.

## Formats

| Format | Library | Notes |
|---|---|---|
| PDF (text layer) | `pypdf` for text, `pdfplumber` for tables and positions | Each page gets a confidence score |
| DOCX | `python-docx` | Headings from paragraph styles, tables from `document.tables` |
| DOC (legacy Word) | LibreOffice headless, converted to DOCX, then `python-docx` | Why this service is a container image |
| XLSX | `openpyxl` (read-only, values not formulas) | One page per sheet; merged cells repeated |
| XLS | `xlrd` | One page per sheet |
| CSV, TXT, MD | standard library | Encoding detected; CSV becomes a table |

## Page confidence

A PDF page goes to ms-ocr when any of these is true:

- fewer than `MIN_CHARS_PER_PAGE` characters, while the page has images (a scan);
- a high share of unreadable characters (broken font encoding);
- the page is mostly one large image, more than `MAX_IMAGE_AREA_RATIO` of its area (a scanned page inside a digital PDF).

## Contract

Invoked by the ms-ingestion workflow.

**Transport:** a Lambda function invoked with a JSON event (`lambda:invoke`). There is no HTTP or gRPC server: Step Functions calls it directly. Errors leave the function as exceptions, and Step Functions retries or catches them by class name (`UnsupportedFileTypeError`, `FileTooLargeError` and `CorruptFileError` go to `MarkFailed`).

```json
// input
{
  "document_id": "doc_123",
  "document_version": "sha256:...",
  "source": {"bucket": "rag-dev-raw", "key": "doc_123/v1/policy.pdf", "filename": "policy.pdf"},
  "metadata": {"title": "Refund policy", "tenant": "acme", "access_groups": ["staff"]},
  "output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/parsed.json"}
}

// output
{"output": {"bucket": "rag-dev-derived", "key": "doc_123/v1/parsed.json"}, "kind": "pdf", "pages": 12, "pages_for_ocr": [3, 7]}
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | |
| `AWS_REGION` | `us-east-1` | Region of the S3 buckets |
| `MIN_CHARS_PER_PAGE` | `50` | Below this, a page with images goes to OCR |
| `MAX_BAD_CHAR_RATIO` | `0.1` | Share of replacement or private-use characters |
| `MAX_IMAGE_AREA_RATIO` | `0.8` | A page mostly covered by one image goes to OCR |
| `MAX_FILE_MB` | `100` | Larger files are rejected |
| `MAX_SHEET_ROWS` | `100000` | Rows read per sheet |
| `SOFFICE_PATH` | `/opt/libreoffice/program/soffice` | LibreOffice binary |
| `SOFFICE_TIMEOUT_SECONDS` | `120` | DOC conversion timeout |

## Layout

```
handler.py                   Lambda entry point: handler = create_handler()
src/
├── configs/settings.py      Settings, read from the environment
├── domains/                 canonical document models, page confidence rules, file types
├── applications/            parse_file use case, FormatParser and ObjectStorage ports, DTOs, errors
├── infrastructures/
│   ├── parsers/             one parser per format: pdf, docx, doc (LibreOffice), spreadsheets, text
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

A Lambda container image, because LibreOffice does not fit in a zip ([`Dockerfile`](Dockerfile)). The image's `CMD` is `handler.handler`. The stack is `rag-parser` in the CDK app under [`infra/`](../infra/README.md):

```bash
cd infra && cdk deploy rag-parser
```
