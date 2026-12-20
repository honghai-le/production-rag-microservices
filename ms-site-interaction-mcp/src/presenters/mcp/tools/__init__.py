from fastmcp import FastMCP

from src.configs.settings import Settings

from . import action_tools, devtools_tools, navigation_tools, page_tools, session_tools


def register_tools(mcp: FastMCP, settings: Settings) -> None:
    # A tool call may attach to the browser, load a page and act: give it more than a page load.
    timeout = settings.CDP_CONNECT_TIMEOUT_SECONDS + settings.NAVIGATION_TIMEOUT_SECONDS + 30
    session_tools.register(mcp, timeout=timeout)
    page_tools.register(mcp, timeout=timeout)
    navigation_tools.register(mcp, timeout=timeout)
    action_tools.register(mcp, timeout=timeout + settings.MAX_WAIT_SECONDS, max_wait_seconds=settings.MAX_WAIT_SECONDS)
    devtools_tools.register(mcp, timeout=timeout)


__all__ = ["register_tools"]
