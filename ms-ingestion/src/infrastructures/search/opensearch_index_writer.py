"""IndexWriterPort adapter: Amazon OpenSearch Service, through the write alias.

Two aliases: knowledge-write (ingestion) and knowledge-live (serving). On a re-embed, a new index is
filled through knowledge-write, then both aliases move to it in one _aliases call.
The index settings and mapping are in index_mapping.json, beside this file.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import boto3
from opensearchpy import AWSV4SignerAuth, OpenSearch, RequestsHttpConnection, helpers
from opensearchpy.exceptions import OpenSearchException

from src.applications.errors import DependencyUnavailableError
from src.domains import index_document_id


def create_opensearch_client(host: str, *, region: str) -> OpenSearch:
    credentials = boto3.Session().get_credentials()
    return OpenSearch(
        hosts=[{"host": host, "port": 443}],
        http_auth=AWSV4SignerAuth(credentials, region, "es"),
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
    )


def _version_query(document_id: str, version: str) -> dict[str, Any]:
    return {"bool": {"filter": [{"term": {"document_id": document_id}}, {"term": {"document_version": version}}]}}


class OpenSearchIndexWriter:
    def __init__(self, client: OpenSearch, *, alias: str) -> None:
        self._client = client
        self._alias = alias

    def bulk_index(self, documents: Iterable[dict[str, Any]]) -> int:
        actions = (
            {"_index": self._alias, "_id": index_document_id(d["chunk_id"], d["document_version"]), "_source": d}
            for d in documents
        )
        try:
            written, errors = helpers.bulk(self._client, actions, chunk_size=200, raise_on_error=False)
        except OpenSearchException as exc:
            raise DependencyUnavailableError("Bulk indexing failed.", cause=exc) from exc
        if errors:
            # Writes are idempotent (fixed _id), so the retried step rewrites everything safely.
            raise DependencyUnavailableError(f"{len(errors)} chunks failed to index.", detail={"first": errors[:1]})
        return int(written)

    def set_status(self, document_id: str, version: str, status: str) -> int:
        try:
            response = self._client.update_by_query(
                index=self._alias,
                body={
                    "query": _version_query(document_id, version),
                    "script": {"source": "ctx._source.status = params.status", "params": {"status": status}},
                },
                refresh=True,
            )
        except OpenSearchException as exc:
            raise DependencyUnavailableError("Status update in the index failed.", cause=exc) from exc
        return int(response["updated"])

    def delete_version(self, document_id: str, version: str) -> int:
        try:
            response = self._client.delete_by_query(
                index=self._alias, body={"query": _version_query(document_id, version)}, refresh=True
            )
        except OpenSearchException as exc:
            raise DependencyUnavailableError("Delete from the index failed.", cause=exc) from exc
        return int(response["deleted"])
