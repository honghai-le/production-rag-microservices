from .documents import router as documents_router
from .health import router as health_router
from .uploads import router as uploads_router

__all__ = ["documents_router", "health_router", "uploads_router"]
