"""The MCP tools: the same use cases as the gRPC servicer, for agents in other projects."""

from __future__ import annotations

import logging
from collections.abc import Callable

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError

from src.applications.dtos import GetFaqAnswerRequest, RetrieveEvidenceRequest
from src.applications.errors import ApplicationError, NotFoundError
from src.domains import UserContext
from src.infrastructures.auth import user_from_claims
from src.presenters.dependencies import ServerState, get_faq_answer_use_case, get_retrieve_evidence_use_case
from src.presenters.mcp.schemas import FaqAnswerOut, SearchResult

logger = logging.getLogger(__name__)


def _caller() -> tuple[UserContext, str]:
    """The signed-in user and the OAuth client, from the verified token. Tool arguments never say who."""
    token = get_access_token()
    if token is None or not token.claims:
        raise ToolError("Not signed in.")
    return user_from_claims(token.claims), token.client_id


def register_tools(mcp: MCPServer, state: Callable[[], ServerState]) -> None:
    @mcp.tool()
    async def search_knowledge(queries: list[str], top_n: int = 8) -> SearchResult:
        """Search the knowledge base for passages that answer the queries.

        Only documents the signed-in user may read are searched. Send one to four short search
        queries that each stand on their own; for a comparison, send one query per side. When
        sufficient is false, say what was not found instead of answering from memory. Cite
        passages by chunk_id.
        """
        user, client_id = _caller()
        logger.info("mcp.search_knowledge client_id=%s user_id=%s queries=%d", client_id, user.user_id, len(queries))
        try:
            evidence = await get_retrieve_evidence_use_case(state()).execute(
                RetrieveEvidenceRequest(queries=tuple(queries), user=user, top_n=top_n)
            )
        except ApplicationError as exc:
            raise ToolError(exc.message) from exc
        return SearchResult.from_evidence(evidence)

    @mcp.tool()
    async def get_faq_answer(faq_id: str) -> FaqAnswerOut:
        """The approved answer of one FAQ entry, by its UUID. Show the answer as it is.

        Fails when the entry does not exist, has expired or is not for this user: search instead.
        """
        user, client_id = _caller()
        logger.info("mcp.get_faq_answer client_id=%s user_id=%s faq_id=%s", client_id, user.user_id, faq_id)
        try:
            answer = await get_faq_answer_use_case(state()).execute(GetFaqAnswerRequest(faq_id=faq_id, user=user))
        except NotFoundError as exc:
            raise ToolError("No FAQ answer for this id. Search the knowledge base instead.") from exc
        except ApplicationError as exc:
            raise ToolError(exc.message) from exc
        return FaqAnswerOut.from_dto(answer)
