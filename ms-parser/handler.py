"""Lambda entry point, the Lambda twin of server.py. Function setting: Handler: handler.handler"""

from src.presenters.lambdas import create_handler

handler = create_handler()
