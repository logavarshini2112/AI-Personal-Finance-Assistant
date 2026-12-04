"""Health and database connectivity endpoints."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pymysql.err import MySQLError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import check_database_health

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Response schema for application liveness check."""

    status: str
    service: str
    version: str
    environment: str


class DatabaseHealthResponse(BaseModel):
    """Response schema for database connectivity and table inspection."""

    status: str
    database: str
    tables: list[str]
    expected_tables: list[str]
    missing_tables: list[str]
    all_expected_tables_present: bool


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Application health check",
)
def health_check() -> HealthResponse:
    """Return service liveness status without querying the database."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
    )


@router.get(
    "/health/db",
    response_model=DatabaseHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="MySQL connectivity and table inspection check",
)
def database_health_check() -> DatabaseHealthResponse | JSONResponse:
    """Verify MySQL connectivity and inspect existing tables in ``ai_finance_db``."""
    settings = get_settings()
    try:
        result = check_database_health()
    except RuntimeError as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "unconfigured",
                "database": settings.DB_NAME,
                "detail": str(exc),
            },
        )
    except (SQLAlchemyError, MySQLError, OSError):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "error",
                "database": settings.DB_NAME,
                "detail": (
                    "Unable to connect to MySQL database. "
                    "Verify DB_HOST, DB_PORT, credentials, and MySQL server availability."
                ),
            },
        )

    db_status = "ok" if result.all_expected_tables_present else "degraded"
    return DatabaseHealthResponse(
        status=db_status,
        database=result.database,
        tables=result.tables,
        expected_tables=result.expected_tables,
        missing_tables=result.missing_tables,
        all_expected_tables_present=result.all_expected_tables_present,
    )
