"""Channels to other internal gRPC services, reached through ECS Service Connect (e.g. retriever:50051).

The same options as ms-chatbot's channels (ms-chatbot/src/infrastructures/grpc_clients/channel.py).
"""

from __future__ import annotations

import json

import grpc


def create_channel(target: str, *, service: str, max_message_bytes: int) -> grpc.aio.Channel:
    """One long-lived HTTP/2 channel per service, shared by every request (calls are multiplexed)."""
    service_config = {
        "methodConfig": [
            {
                "name": [{"service": service}],
                # Servers map "safe to retry" failures to UNAVAILABLE. Retries count against the deadline.
                "retryPolicy": {
                    "maxAttempts": 2,
                    "initialBackoff": "0.1s",
                    "maxBackoff": "0.5s",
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
