"""Channel to ms-guardrail through the internal load balancer (synchronous: the steps run on Lambda)."""

from __future__ import annotations

import json

import grpc


def create_channel(target: str, *, service: str, max_message_bytes: int) -> grpc.Channel:
    """One channel per execution environment, kept across invocations.

    Lambda freezes the environment between invocations, so a kept connection can be dead when it thaws.
    The first call then fails with UNAVAILABLE, and the retry policy below reconnects.
    """
    service_config = {
        "methodConfig": [
            {
                "name": [{"service": service}],
                # ms-guardrail maps "safe to retry" failures to UNAVAILABLE (see protos/README.md).
                "retryPolicy": {
                    "maxAttempts": 3,
                    "initialBackoff": "0.2s",
                    "maxBackoff": "2s",
                    "backoffMultiplier": 2,
                    "retryableStatusCodes": ["UNAVAILABLE"],
                },
            }
        ]
    }
    options = [
        ("grpc.service_config", json.dumps(service_config)),
        ("grpc.enable_retries", 1),
        ("grpc.max_send_message_length", max_message_bytes),
        ("grpc.max_receive_message_length", max_message_bytes),
    ]
    # TLS to the load balancer's HTTPS listener. Its certificate must chain to a root this runtime trusts:
    # an ACM public certificate does; a private CA needs root_certificates= in ssl_channel_credentials.
    return grpc.secure_channel(target, grpc.ssl_channel_credentials(), options=options)
