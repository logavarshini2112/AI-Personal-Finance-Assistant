"""SQLAlchemy ORM model mapped to the existing MySQL ``transactions`` table."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DECIMAL, DATE, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.category import Category
    from app.db.models.user import User


class Transaction(Base):
    """ORM mapping for the pre-existing ``ai_finance_db.transactions`` table."""

    __tablename__ = "transactions"
    __table_args__ = (
        Index("user_id", "user_id"),
        Index("category_id", "category_id"),
    )

    transaction_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", name="transactions_ibfk_1"),
        nullable=False,
    )
    category_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("categories.category_id", name="transactions_ibfk_2"),
        nullable=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        DECIMAL(12, 2),
        nullable=False,
    )
    transaction_type: Mapped[str] = mapped_column(
        Enum(
            "INCOME",
            "EXPENSE",
            name="transaction_type",
            native_enum=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    transaction_date: Mapped[date] = mapped_column(
        DATE,
        nullable=False,
    )

    user: Mapped["User"] = relationship()
    category: Mapped["Category | None"] = relationship()
