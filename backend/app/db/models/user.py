"""SQLAlchemy ORM model mapped to the existing MySQL ``users`` table."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Integer, String, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.financial_profile import FinancialProfile
    from app.db.models.user_profile import UserProfile


class User(Base):
    """ORM mapping for the pre-existing ``ai_finance_db.users`` table."""

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP,
        nullable=True,
        server_default=func.current_timestamp(),
    )

    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        passive_deletes="all",
    )
    financial_profile: Mapped["FinancialProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        passive_deletes="all",
    )
