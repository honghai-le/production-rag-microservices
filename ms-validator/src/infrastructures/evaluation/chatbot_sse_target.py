"""ChatTargetPort adapter: calls the deployed ms-chatbot over REST and SSE, like a user, and records what happened."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import httpx

from src.domains import CaseResult, GoldenCase

TokenProvider = Callable[[GoldenCase], Awaitable[str]]


class ChatbotSseTarget:
    def __init__(self, base_url: str, *, token_provider: TokenProvider, timeout: float = 60.0) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self._token_provider = token_provider  # a test-user token for the case's user profile

    async def ask(self, case: GoldenCase) -> CaseResult:
        # TODO: POST /api/v1/chat with the token and read the SSE events (self._http.stream + aiter_lines);
        # record scenario, answer text, verified, first-token and total latency; read retrieved
        # document ids from the debug header, which only non-production stages send.
        raise NotImplementedError

    async def aclose(self) -> None:
        await self._http.aclose()
