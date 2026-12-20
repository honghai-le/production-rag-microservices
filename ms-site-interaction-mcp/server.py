"""Local entry point. The container runs the same app with uvicorn (see the Dockerfile)."""

import uvicorn

from src.configs.settings import get_settings

if __name__ == "__main__":
    uvicorn.run("src.presenters.mcp.app:create_app", factory=True, host="0.0.0.0", port=get_settings().MCP_PORT)
