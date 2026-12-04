"""SQLAlchemy Engine, session factory, dependency injection, and table inspection."""

from collections.abc import Generator
from dataclasses import dataclass
from threading import Lock

from pymysql.err import MySQLError
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

EXPECTED_TABLES: tuple[str, ...] = (
    "users",
    "user_profiles",
    "financial_profiles",
    "categories",
    "transactions",
)

_engine_lock = Lock()
_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


@dataclass(frozen=True, slots=True)
class DatabaseInspectionResult:
    """Result of a read-only database connectivity and table inspection check."""

    database: str
    tables: list[str]
    expected_tables: list[str]
    missing_tables: list[str]
    all_expected_tables_present: bool


def _sanitize_error_message(exc: Exception) -> str:
    """Return an error summary with any configured DB password scrubbed."""
    message = str(exc)
    secret = get_settings().DB_PASSWORD.get_secret_value()
    if secret:
        message = message.replace(secret, "***")
    return f"{type(exc).__name__}: {message}"


def get_engine() -> Engine:
    """Return a singleton SQLAlchemy Engine configured for MySQL via PyMySQL."""
    global _engine, _session_factory

    if _engine is None:
        with _engine_lock:
            if _engine is None:
                settings = get_settings()
                _engine = create_engine(
                    settings.build_database_url(),
                    pool_pre_ping=True,
                    pool_recycle=settings.DB_POOL_RECYCLE,
                    pool_size=settings.DB_POOL_SIZE,
                    max_overflow=settings.DB_MAX_OVERFLOW,
                    connect_args={"connect_timeout": settings.DB_CONNECT_TIMEOUT},
                    echo=False,
                    future=True,
                )
                _session_factory = sessionmaker(
                    bind=_engine,
                    autoflush=False,
                    autocommit=False,
                    expire_on_commit=False,
                )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured SQLAlchemy sessionmaker."""
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def dispose_engine() -> None:
    """Dispose the SQLAlchemy connection pool cleanly on application shutdown."""
    global _engine, _session_factory

    with _engine_lock:
        if _engine is not None:
            _engine.dispose()
            _engine = None
            _session_factory = None


def inspect_existing_tables(engine: Engine | None = None) -> DatabaseInspectionResult:
    """Use SQLAlchemy Inspector to list existing tables in ``ai_finance_db`` without modifying schema."""
    settings = get_settings()
    target_engine = engine or get_engine()
    inspector = inspect(target_engine)
    found_tables = sorted(inspector.get_table_names())
    missing = [table for table in EXPECTED_TABLES if table not in found_tables]

    return DatabaseInspectionResult(
        database=settings.DB_NAME,
        tables=found_tables,
        expected_tables=list(EXPECTED_TABLES),
        missing_tables=missing,
        all_expected_tables_present=len(missing) == 0,
    )


def check_database_health() -> DatabaseInspectionResult:
    """Verify MySQL connectivity (``SELECT 1``) and inspect existing tables."""
    settings = get_settings()
    if not settings.is_db_configured:
        missing = ", ".join(settings.missing_db_settings())
        raise RuntimeError(
            f"Database credentials are not configured yet ({missing})."
        )

    session_factory = get_session_factory()
    try:
        with session_factory() as session:
            session.execute(text("SELECT 1"))
        return inspect_existing_tables(get_engine())
    except (SQLAlchemyError, MySQLError, OSError) as exc:
        logger.error(
            "Database health check failed for %s:%s/%s (%s)",
            settings.DB_HOST,
            settings.DB_PORT,
            settings.DB_NAME,
            _sanitize_error_message(exc),
        )
        raise
