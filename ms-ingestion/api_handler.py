"""Lambda entry point of the upload and review API (API Gateway HTTP API). Handler: api_handler.handler

Mangum turns the API Gateway event into an ASGI request for the same FastAPI app server.py runs locally.
lifespan="off": Mangum would run the lifespan on every invocation, so clients are built on first use
instead (src/presenters/clients.py) and kept for the life of the execution environment.
"""

from mangum import Mangum

from src.presenters.apis import create_app

handler = Mangum(create_app(), lifespan="off")
