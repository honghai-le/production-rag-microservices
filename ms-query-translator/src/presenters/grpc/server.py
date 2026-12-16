from __future__ import annotations

import asyncio
import logging
import signal

import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from grpc_reflection.v1alpha import reflection
from rag.query_translator.v1 import query_translator_pb2, query_translator_pb2_grpc

from src.configs.settings import Settings, get_settings
from src.presenters.grpc.dependencies import ServerState, build_state, close_state
from src.presenters.grpc.servicers import QueryTranslatorServicer

logger = logging.getLogger(__name__)

SERVICE_NAME = query_translator_pb2.DESCRIPTOR.services_by_name["QueryTranslatorService"].full_name


def create_server(settings: Settings, state: ServerState) -> tuple[grpc.aio.Server, health.aio.HealthServicer]:
    server = grpc.aio.server(
        options=[
            ("grpc.max_receive_message_length", settings.GRPC_MAX_MESSAGE_BYTES),
            ("grpc.max_send_message_length", settings.GRPC_MAX_MESSAGE_BYTES),
            ("grpc.keepalive_permit_without_calls", 1),
            ("grpc.http2.min_ping_interval_without_data_ms", 10_000),
        ],
        maximum_concurrent_rpcs=settings.GRPC_MAX_CONCURRENT_RPCS,
    )
    query_translator_pb2_grpc.add_QueryTranslatorServiceServicer_to_server(QueryTranslatorServicer(state), server)

    health_servicer = health.aio.HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)

    # Reflection lets grpcurl list and call the service without the .proto file. Off in production.
    if settings.ENVIRONMENT != "production":
        reflection.enable_server_reflection((SERVICE_NAME, health.SERVICE_NAME, reflection.SERVICE_NAME), server)

    # Plaintext inside the VPC: Service Connect encrypts between its proxies; the internal
    # load balancer (where there is one) terminates TLS.
    server.add_insecure_port(f"0.0.0.0:{settings.GRPC_PORT}")
    return server, health_servicer


async def serve() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL.upper())

    state = await build_state(settings)
    server, health_servicer = create_server(settings, state)
    await server.start()
    for name in ("", SERVICE_NAME):
        await health_servicer.set(name, health_pb2.HealthCheckResponse.SERVING)
    logger.info("%s listening on port %s", settings.APP_NAME, settings.GRPC_PORT)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()

    # ECS sends SIGTERM: report NOT_SERVING, let the calls in flight finish, then close the clients.
    for name in ("", SERVICE_NAME):
        await health_servicer.set(name, health_pb2.HealthCheckResponse.NOT_SERVING)
    await server.stop(settings.GRPC_SHUTDOWN_GRACE_SECONDS)
    await close_state(state)
