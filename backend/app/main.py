"""FastAPI application entry point."""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import dispose_engine

configure_logging()
logger = get_logger(__name__)

_SENSITIVE_VALIDATION_FIELDS = frozenset(
    {"password", "password_hash", "new_password", "current_password"}
)


def _redact_sensitive_value(value: Any) -> Any:
    """Recursively mask sensitive keys inside validation input payloads."""
    if isinstance(value, Mapping):
        return {
            key: (
                "[REDACTED]"
                if str(key).lower() in _SENSITIVE_VALIDATION_FIELDS
                else _redact_sensitive_value(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_sensitive_value(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_sensitive_value(item) for item in value]
    return value


def _sanitize_validation_errors(errors: Any) -> list[dict[str, Any]]:
    """Strip sensitive field values from FastAPI/Pydantic 422 error payloads."""
    sanitized: list[dict[str, Any]] = []
    for err in errors:
        entry = dict(err)
        loc = entry.get("loc", ())
        is_sensitive_loc = any(
            str(part).lower() in _SENSITIVE_VALIDATION_FIELDS for part in loc
        )
        if "input" in entry:
            entry["input"] = (
                "[REDACTED]"
                if is_sensitive_loc
                else _redact_sensitive_value(entry["input"])
            )
        if isinstance(entry.get("ctx"), Mapping):
            entry["ctx"] = {
                key: str(val) if isinstance(val, Exception) else val
                for key, val in entry["ctx"].items()
            }
        sanitized.append(entry)
    return sanitized


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Handle startup logging and clean resource disposal on shutdown."""
    settings = get_settings()
    logger.info(
        "Starting %s v%s (env=%s, db=%s:%s/%s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
        settings.DB_HOST,
        settings.DB_PORT,
        settings.DB_NAME,
    )
    if not settings.is_db_configured:
        logger.warning(
            "Database configuration is incomplete (%s). Update backend/.env before calling /health/db.",
            ", ".join(settings.missing_db_settings()),
        )
    try:
        yield
    finally:
        dispose_engine()
        logger.info("Application shutdown complete; database engine disposed.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    enable_docs = settings.APP_ENV != "production" or settings.DEBUG

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs" if enable_docs else None,
        redoc_url="/redoc" if enable_docs else None,
        openapi_url="/openapi.json" if enable_docs else None,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @application.middleware("http")
    async def add_security_headers(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = _sanitize_validation_errors(exc.errors())
        logger.info(
            "Validation error on %s %s (%d issue(s))",
            request.method,
            request.url.path,
            len(sanitized_errors),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": jsonable_encoder(sanitized_errors)},
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled exception on %s %s (%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    application.include_router(api_router)
    return application


app = create_app()
