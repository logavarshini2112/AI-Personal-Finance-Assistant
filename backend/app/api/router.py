"""Central API router aggregating health and domain endpoints."""

from fastapi import APIRouter

from app.api.routes.categories import router as categories_router
from app.api.routes.financial_profiles import router as financial_profiles_router
from app.api.routes.health import router as health_router
from app.api.routes.transactions import router as transactions_router
from app.api.routes.user_profiles import router as user_profiles_router
from app.api.routes.users import router as users_router
from app.core.config import get_settings

settings = get_settings()

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(categories_router, prefix=settings.API_PREFIX)
api_router.include_router(transactions_router, prefix=settings.API_PREFIX)
api_router.include_router(users_router, prefix=settings.API_PREFIX)
api_router.include_router(user_profiles_router, prefix=settings.API_PREFIX)
api_router.include_router(financial_profiles_router, prefix=settings.API_PREFIX)
