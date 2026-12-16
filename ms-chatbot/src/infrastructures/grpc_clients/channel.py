"""Channels to the internal gRPC services, reached through ECS Service Connect (e.g. guardrail:50051)."""

from __future__ import annotations

import json

import grpc

from src.infrastructures.context import request_id_var


def create_channel(target: str, *, service: str, max_message_bytes: int) -> grpc.aio.Channel:
    """One long-lived HTTP/2 channel per service, shared by every request (calls are multiplexed)."""
    service_config = {
        "methodConfig": [
            {
                "name": [{"service": service}],
                # Servers map "safe to retry" failures to UNAVAILABLE (see protos/README.md).
                # Retries count against the call's deadline.
                "retryPolicy": {
                    "maxAttempts": 3,
                    "initialBackoff": "0.1s",
                    "maxBackoff": "1s",
                    "backoffMultiplier": 2,
                    "retryableStatusCodes": ["UNAVAILABLE"],
                },
            }
        ]
    }
    options = [
        ("grpc.service_config", json.dumps(service_config)),
        ("grpc.enable_retries", 1),
        ("grpc.keepalive_time_ms", 30_000),
        ("grpc.keepalive_timeout_ms", 10_000),
        ("grpc.max_send_message_length", max_message_bytes),
        ("grpc.max_receive_message_length", max_message_bytes),
    ]
    # Plaintext to the local Service Connect proxy. Turn on Service Connect TLS to encrypt between tasks.
    return grpc.aio.insecure_channel(target, options=options)


def outgoing_metadata() -> tuple[tuple[str, str], ...]:
    """x-request-id of the HTTP request being served, so logs of every service can be joined."""
    request_id = request_id_var.get()
    return (("x-request-id", request_id),) if request_id else ()
