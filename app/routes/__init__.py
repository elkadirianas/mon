from .auth import router as auth_router
from .users import router as users_router
from .monitoring import router as monitoring_router
from .alerts import router as alerts_router
from .reports import router as reports_router

__all__ = ["auth_router", "users_router", "monitoring_router", "alerts_router", "reports_router"]
