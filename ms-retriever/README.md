# ms-retriever

Finds evidence in the knowledge base and serves the approved FAQ answers. It never writes an answer: ms-chatbot does that from the passages this service returns.

It has two presenters over the same use cases:

- **gRPC** for ms-chatbot, inside the VPC.
- **MCP** (streamable HTTP, OAuth) for agents in other projects. They get the same search and the same access rules without going through the chatbot.

> **Template:** the structure, contracts and configuration are in place. Tests and parts of the adapters are still `TODO`.

## Contract

### gRPC

The contract is [`rag.retriever.v1.RetrieverService`](../protos/rag/retriever/v1/retriever.proto). Over gRPC the caller is trusted to send the user context. ms-chatbot takes it from the verified token, never from a model.

```bash
grpcurl -plaintext -H 'x-request-id: it_123' -d '{
  "interaction_id": "it_123",
  "user": {"user_id": "u_1", "tenant": "acme", "groups": ["all-staff"], "roles": ["customer"]},
  "queries": ["Pro plan price per user", "Team plan price per user"]
}' localhost:50051 rag.retriever.v1.RetrieverService/Retrieve
```

```json
{
  "passages": [
    {"chunkId": "doc_12#4", "documentId": "doc_12", "documentVersion": "3", "title": "Plans and pricing",
     "text": "The Pro plan costs 12 per user per month ...", "page": 2, "sourceUri": "s3://knowledge/plans.pdf",
     "score": 0.91, "matchedQueries": [0]},
    {"chunkId": "doc_12#5", "documentId": "doc_12", "documentVersion": "3", "title": "Plans and pricing",
     "text": "The Team plan costs 10 per user per month for 10 users or more ...", "page": 2,
     "sourceUri": "s3://knowledge/plans.pdf", "score": 0.88, "matchedQueries": [1]}
  ],
  "coverage": [
    {"query": "Pro plan price per user", "bestScore": 0.91, "sufficient": true},
    {"query": "Team plan price per user", "bestScore": 0.88, "sufficient": true}
  ],
  "sufficient": true,
  "indexVersion": "knowledge-v7"
}
```

`GetFaqAnswer` takes the `faq_id` from the routing decision and returns the reviewed answer. It returns `NOT_FOUND` when the entry does not exist, has expired or is not for one of the user's roles. All three give the same error, so a caller cannot learn which entries exist for other audiences. ms-chatbot then searches instead.

### MCP

The endpoint is `POST /mcp` on port 8080. It is stateless and returns JSON responses, so any task behind the load balancer can serve any request.

| Tool | Arguments | Returns |
|---|---|---|
| `search_knowledge` | `queries` (1 to 4), `top_n` | Passages, coverage per query, `sufficient`, `index_version` |
| `get_faq_answer` | `faq_id` | Question, approved answer, FAQ version; a tool error that says to search on a miss |

- **Auth:** an OAuth 2.1 resource server. Every request needs a bearer token from `MCP_ISSUER_URL` for audience `MCP_AUDIENCE`, with the scopes in `MCP_REQUIRED_SCOPES`.
- **No token:** the request gets `401`, with the protected-resource metadata URL, so MCP clients can discover the authorization server.
- **Who the user is:** the user, tenant, groups and roles come from the token's claims only. No tool argument can name a user or widen the access filter.
- **Host check:** only the Host headers in `MCP_ALLOWED_HOSTS` are accepted, which stops DNS rebinding. Behind a load balancer, list its DNS name and the public host name.

## How it works

1. **Clean the queries.** Collapse whitespace, remove duplicates, and allow 1 to `MAX_QUERIES` (4, the same as ms-routing's `max_search_queries`).
2. **Embed them all in one call** to the ms-embedder Lambda (`input_type: search_query`).
3. **Hybrid search per query.**
   - BM25 and k-NN run on the live alias, every search of every query at once.
   - The access filter is part of each search: tenant, groups, `status: live`, validity dates. For k-NN it is applied inside the search, so the top k is never filled with chunks the user may not read.
4. **Fuse per query** with reciprocal rank fusion. It uses ranks only, because BM25 scores and cosine similarities are on different scales.
5. **Rerank per query** with Cohere Rerank 3.5, against that query alone. A passage that answers one side of a comparison scores low against all the queries joined together. Passages under `MIN_PASSAGE_SCORE` are dropped.
6. **Coverage.** A query is covered when its best passage reaches `MIN_RERANK_SCORE`. The evidence is `sufficient` only when every query is covered. Otherwise ms-chatbot answers what it can and says what it could not find.
7. **Merge.** Take the best passage of each query in turn, then the second best of each, up to `top_n`. Sorting by score instead could fill every slot with passages about one side.

The index version (the concrete index behind the alias) is cached for `INDEX_VERSION_CACHE_SECONDS`. It is part of ms-chatbot's answer cache key, so a reindex makes cached answers miss.

## FAQ

- The answers come from [`config/faq.yaml`](../config/faq.yaml), the same file whose questions ms-query-translator puts in its prompt.
- It is reloaded every `CONFIG_REFRESH_SECONDS`. If a reload fails, the last good version stays in use.
- The service does not start without a valid FAQ.
- It sits behind `FaqStorePort`, so the move to a database changes one adapter.

## Configuration

All settings come from environment variables ([`src/configs/settings.py`](src/configs/settings.py)).

| Variable | Default | Meaning |
|---|---|---|
| `ENVIRONMENT` | `development` | gRPC reflection is turned off in `production` |
| `AWS_REGION` | `us-east-1` | Bedrock, Lambda and OpenSearch Region |
| `GRPC_PORT`, `GRPC_MAX_CONCURRENT_RPCS`, `GRPC_MAX_MESSAGE_BYTES`, `GRPC_SHUTDOWN_GRACE_SECONDS` | `50051`, `200`, 4 MiB, `20` | gRPC server |
| `EMBEDDER_FUNCTION_NAME` | required | ms-embedder Lambda |
| `OPENSEARCH_HOST`, `OPENSEARCH_INDEX_ALIAS` | required, `knowledge-live` | Knowledge index |
| `INDEX_VERSION_CACHE_SECONDS` | `60` | How long the alias lookup is reused |
| `RERANK_MODEL_ID` | `cohere.rerank-v3-5:0` | Reranker on Bedrock |
| `MAX_QUERIES` | `4` | Queries per call |
| `CANDIDATES_PER_QUERY` | `40` | Hits per search, and per query after fusion |
| `RERANK_TOP_N`, `MAX_TOP_N` | `8`, `20` | Default and largest number of passages returned |
| `MIN_RERANK_SCORE` | `0.3` | A query whose best passage is below this is not covered |
| `MIN_PASSAGE_SCORE` | `0.1` | Passages below this are dropped |
| `FAQ_SOURCE`, `FAQ_FILE`, `CONFIG_REFRESH_SECONDS` | `file`, `config/faq.yaml`, `60` | FAQ |
| `MCP_PORT` | `8080` | MCP app port |
| `MCP_RESOURCE_URL`, `MCP_ISSUER_URL`, `MCP_JWKS_URL`, `MCP_AUDIENCE` | required for MCP | OAuth resource server |
| `MCP_REQUIRED_SCOPES` | `["knowledge:read"]` | Scopes every MCP call needs |
| `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS` | required for MCP, `[]` | Host and Origin headers accepted |

## Layout

```
server.py                      starts the gRPC server
src/
├── configs/settings.py
├── domains/                   passages, coverage, FAQ entries; rank fusion; the per-query merge
├── applications/              RetrieveEvidence and GetFaqAnswer use cases; embedder, index, reranker and
│                              FAQ store ports; DTOs, errors
├── infrastructures/
│   ├── embedders/             ms-embedder Lambda
│   ├── search/                OpenSearch (BM25, k-NN, access filter), Cohere Rerank on Bedrock
│   ├── faq/                   FAQ file store and parser
│   ├── configs/               file loader, the refreshing source
│   └── auth/                  JWT verifier for the MCP presenter
└── presenters/
    ├── dependencies.py        state shared by both presenters
    ├── grpc/                  server, servicer, error mapping, metadata, health check
    └── mcp/                   MCPServer, tools, output schemas, health check
generated/                     gRPC code generated from protos/ (not committed)
tests/                         grpc/, mcp/, unit/
```

## Run and deploy

```bash
docker build --platform linux/arm64 -f ms-retriever/Dockerfile -t ms-retriever .   # from the repository root
```

One image runs as two ECS Fargate services:

- **gRPC:** the default command, behind ECS Service Connect as `retriever:50051`.
- **MCP:** runs `uvicorn src.presenters.mcp.app:create_app --factory --host 0.0.0.0 --port 8080`, behind an HTTPS load balancer.

Both are in the stack `rag-retriever` in the CDK app under [`infra/`](../infra/README.md).
