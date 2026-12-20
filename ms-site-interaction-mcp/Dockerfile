# syntax=docker/dockerfile:1
# Build from the repository root, because config/ is shared:
#   docker build --platform linux/arm64 -f ms-site-interaction-mcp/Dockerfile -t ms-site-interaction-mcp .
#
# The deployed image holds no browser: browsers run in Amazon Bedrock AgentCore and this service
# drives them over CDP. For a local container with the local backend, build with
#   --build-arg INSTALL_CHROMIUM=true
FROM public.ecr.aws/docker/library/python:3.13-slim

ARG INSTALL_CHROMIUM=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

RUN addgroup --system --gid 1001 app && \
    adduser --system --uid 1001 --ingroup app --home /home/app app

WORKDIR /app
COPY ms-site-interaction-mcp/requirements.txt ./requirements.txt

RUN pip install --no-cache-dir --timeout=200 -r requirements.txt && \
    if [ "$INSTALL_CHROMIUM" = "true" ]; then python -m playwright install --with-deps chromium; fi

COPY ms-site-interaction-mcp/server.py ./server.py
COPY ms-site-interaction-mcp/src/ ./src/
# The site list (SITE_POLICY_FILE) when it is not read from AppConfig.
COPY config/ ./config/
RUN chown -R app:app /app

USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["python", "-m", "src.presenters.mcp.healthcheck"]

CMD ["uvicorn", "src.presenters.mcp.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]
