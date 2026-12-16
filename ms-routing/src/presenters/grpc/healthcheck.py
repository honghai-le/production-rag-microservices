"""Container health check: python -m src.presenters.grpc.healthcheck exits 0 while the server is SERVING."""

from __future__ import annotations

import sys

import grpc
from grpc_health.v1 import health_pb2, health_pb2_grpc

from src.configs.settings import get_settings


def main() -> int:
    with grpc.insecure_channel(f"127.0.0.1:{get_settings().GRPC_PORT}") as channel:
        try:
            response = health_pb2_grpc.HealthStub(channel).Check(health_pb2.HealthCheckRequest(service=""), timeout=2)
        except grpc.RpcError:
            return 1
    return 0 if response.status == health_pb2.HealthCheckResponse.SERVING else 1


if __name__ == "__main__":
    sys.exit(main())
