"""KnowledgeIndexPort adapter: Amazon OpenSearch Service, BM25 and k-NN on the live alias (async client).

Index fields are written by ms-ingestion (see its README): chunk_id, document_id, document_version,
title, text, context_header, page, source_uri, tenant, access_groups, status, valid_from, valid_to,
embedding (knn_vector).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import boto3
from opensearchpy import AsyncHttpConnection, AsyncOpenSearch, AWSV4SignerAsyncAuth
from opensearchpy.exceptions import OpenSearchException

from src.applications.errors import DependencyUnavailableError
from src.domains import Passage, UserContext

SOURCE_FIELDS = ["chunk_id", "document_id", "document_version", "title", "text", "page", "source_uri"]


def create_opensearch_client(host: str, *, region: str) -> AsyncOpenSearch:
    """SigV4-signed client with the task role's credentials (refreshed by boto3)."""
    auth = AWSV4SignerAsyncAuth(boto3.Session().get_credentials(), region, "es")
    return AsyncOpenSearch(
        hosts=[{"host": host, "port": 443}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=AsyncHttpConnection,
    )


class OpenSearchKnowledgeIndex:
    def __init__(self, client: AsyncOpenSearch, *, alias: str) -> None:
        self._client = client
        self._alias = alias

    async def keyword_search(self, query: str, user: UserContext, *, size: int) -> list[Passage]:
        body = {
            "size": size,
            "_source": SOURCE_FIELDS,
            "query": {
                "bool": {
                    "must": [{"multi_match": {"query": query, "fields": ["title^2", "context_header", "text"]}}],
                    "filter": self._access_filter(user),
                }
            },
        }
        return self._passages(await self._search(body))

    async def vector_search(self, vector: list[float], user: UserContext, *, size: int) -> list[Passage]:
        # Efficient k-NN filtering: the filter is applied during the search, not after it.
        knn = {"vector": vector, "k": size, "filter": {"bool": {"filter": self._access_filter(user)}}}
        body = {"size": size, "_source": SOURCE_FIELDS, "query": {"knn": {"embedding": knn}}}
        return self._passages(await self._search(body))

    async def index_version(self) -> str:
        # The concrete index behind the alias, e.g. knowledge-v7: part of the answer cache key.
        try:
            aliases = await self._client.indices.get_alias(name=self._alias)
        except OpenSearchException as exc:
            raise DependencyUnavailableError("OpenSearch alias lookup failed.", cause=exc) from exc
        return str(next(iter(aliases)))

    async def _search(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            response: dict[str, Any] = await self._client.search(index=self._alias, body=body)
        except OpenSearchException as exc:
            raise DependencyUnavailableError("OpenSearch search failed.", cause=exc) from exc
        return response

    @staticmethod
    def _access_filter(user: UserContext) -> list[dict[str, Any]]:
        now = datetime.now(UTC).isoformat()
        still_valid = {"bool": {"must_not": {"exists": {"field": "valid_to"}}}}
        return [
            {"term": {"tenant": user.tenant}},
            {"terms": {"access_groups": list(user.groups) or ["__none__"]}},
            {"term": {"status": "live"}},
            {"range": {"valid_from": {"lte": now}}},
            {"bool": {"should": [{"range": {"valid_to": {"gt": now}}}, still_valid]}},
        ]

    @staticmethod
    def _passages(response: dict[str, Any]) -> list[Passage]:
        return [
            Passage(
                chunk_id=hit["_source"]["chunk_id"],
                document_id=hit["_source"]["document_id"],
                document_version=hit["_source"]["document_version"],
                title=hit["_source"]["title"],
                text=hit["_source"]["text"],
                page=hit["_source"].get("page"),
                source_uri=hit["_source"]["source_uri"],
                score=hit["_score"],
            )
            for hit in response["hits"]["hits"]
        ]
