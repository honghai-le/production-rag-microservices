# syntax=docker/dockerfile:1
# Build from the repository root, because the .proto contracts are shared:
#   docker build --platform linux/arm64 -f ms-chatbot/Dockerfile -t ms-chatbot .

# Stage 1: generate the gRPC code from protos/ (nothing generated is committed).
FROM public.ecr.aws/docker/library/python:3.13-slim AS protos
RUN pip install --no-cache-dir grpcio-tools==1.80.1
COPY protos/ /protos/
RUN mkdir /generated && python -m grpc_tools.protoc -I /protos \
      --python_out=/generated --grpc_python_out=/generated --pyi_out=/generated \
      /protos/rag/guardrail/v1/guardrail.proto \
      /protos/rag/orchestrator/v1/orchestrator.proto \
      /protos/rag/query_translator/v1/query_translator.proto \
      /protos/rag/retriever/v1/retriever.proto \
      /protos/rag/routing/v1/routing.proto \
      /protos/rag/validator/v1/validator.proto

FROM public.ecr.aws/docker/library/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/generated

RUN addgroup --system --gid 1001 app && \
    adduser --system --uid 1001 --ingroup app --home /home/app app

WORKDIR /app
COPY ms-chatbot/requirements.txt ./requirements.txt

RUN pip install --no-cache-dir --timeout=200 -r requirements.txt

COPY --from=protos /generated/ ./generated/
COPY ms-chatbot/server.py ./server.py
COPY ms-chatbot/src/ ./src/
RUN chown -R app:app /app

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
