from __future__ import annotations

import asyncio
import socket


class DnsResolver:
    """Implements HostResolverPort with the system resolver.

    This checks the name from this service's network, which is not always the browser's: the network
    allowlist around the browser is what holds when the two disagree (DNS rebinding, split DNS).
    """

    def __init__(self, *, timeout_seconds: float) -> None:
        self._timeout_seconds = timeout_seconds

    async def resolve(self, host: str) -> tuple[str, ...]:
        loop = asyncio.get_running_loop()
        try:
            answers = await asyncio.wait_for(
                loop.getaddrinfo(host, None, type=socket.SOCK_STREAM), timeout=self._timeout_seconds
            )
        except (OSError, TimeoutError):
            return ()
        return tuple(dict.fromkeys(str(answer[4][0]) for answer in answers))
