"""SQLAlchemy ORM model mapped to the existing MySQL ``financial_profiles`` table."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DECIMAL, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.user import User


class FinancialProfile(Base):
    """ORM mapping for the pre-existing ``ai_finance_db.financial_profiles`` table."""

    __tablename__ = "financial_profiles"

    financial_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id"),
        nullable=False,
        unique=True,
    )
    monthly_income: Mapped[Decimal] = mapped_column(
        DECIMAL(12, 2),
        nullable=False,
        server_default=text("0.00"),
    )
    monthly_expenses: Mapped[Decimal] = mapped_column(
        DECIMAL(12, 2),
        nullable=False,
        server_default=text("0.00"),
    )
    currency: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default=text("'INR'"),
    )
    financial_goal: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    user: Mapped["User"] = relationship(back_populates="financial_profile")
