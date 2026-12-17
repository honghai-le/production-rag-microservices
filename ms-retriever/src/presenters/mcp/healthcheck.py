"""Container health check of the MCP service: exits 0 while GET /health answers 200."""

from __future__ import annotations

import sys
import urllib.request

from src.configs.settings import get_settings


def main() -> int:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{get_settings().MCP_PORT}/health", timeout=2) as response:
            return 0 if response.status == 200 else 1
    except OSError:
        return 1


if __name__ == "__main__":
    sys.exit(main())
