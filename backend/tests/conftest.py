"""Pytest fixtures providing an isolated in-memory SQLite test database.

This test configuration overrides ``get_db`` so tests never read from or
write to the existing MySQL ``ai_finance_db`` database.
"""

from collections.abc import Generator
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.models.category import Category  # noqa: E402
from app.db.models.financial_profile import FinancialProfile  # noqa: E402
from app.db.models.transaction import Transaction  # noqa: E402
from app.db.models.user import User  # noqa: E402
from app.db.models.user_profile import UserProfile  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create a fresh isolated in-memory SQLite database per test."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Category.__table__.create(bind=test_engine)
    User.__table__.create(bind=test_engine)
    UserProfile.__table__.create(bind=test_engine)
    FinancialProfile.__table__.create(bind=test_engine)
    Transaction.__table__.create(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Transaction.__table__.drop(bind=test_engine)
        FinancialProfile.__table__.drop(bind=test_engine)
        UserProfile.__table__.drop(bind=test_engine)
        User.__table__.drop(bind=test_engine)
        Category.__table__.drop(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated in-memory DB session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
