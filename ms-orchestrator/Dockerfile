# syntax=docker/dockerfile:1
# Build from the repository root, because the .proto contracts are shared:
#   docker build --platform linux/arm64 -f ms-orchestrator/Dockerfile -t ms-orchestrator .

# Stage 1: generate the gRPC code from protos/ (nothing generated is committed).
FROM public.ecr.aws/docker/library/python:3.13-slim AS protos
RUN pip install --no-cache-dir grpcio-tools==1.80.1
COPY protos/ /protos/
RUN mkdir /generated && python -m grpc_tools.protoc -I /protos \
      --python_out=/generated --grpc_python_out=/generated --pyi_out=/generated \
      /protos/rag/routing/v1/routing.proto \
      /protos/rag/query_translator/v1/query_translator.proto \
      /protos/rag/orchestrator/v1/orchestrator.proto \
      /protos/rag/retriever/v1/retriever.proto

FROM public.ecr.aws/docker/library/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/generated

RUN addgroup --system --gid 1001 app && \
    adduser --system --uid 1001 --ingroup app --home /home/app app

WORKDIR /app
COPY ms-orchestrator/requirements.txt ./requirements.txt

RUN pip install --no-cache-dir --timeout=200 -r requirements.txt

COPY --from=protos /generated/ ./generated/
COPY ms-orchestrator/server.py ./server.py
COPY ms-orchestrator/src/ ./src/
# Policy, scope and FAQ shared with ms-routing and ms-query-translator (POLICY_FILE, SCOPE_FILE,
# FAQ_FILE). Used when the *_SOURCE is file, and the reviewed source of the AppConfig profiles.
COPY config/ ./config/
RUN chown -R app:app /app

USER app
EXPOSE 50051
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["python", "-m", "src.presenters.grpc.healthcheck"]

CMD ["python", "server.py"]
