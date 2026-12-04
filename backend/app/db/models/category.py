"""SQLAlchemy ORM model mapped to the existing MySQL ``categories`` table."""

from sqlalchemy import Enum, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Category(Base):
    """ORM mapping for the pre-existing ``ai_finance_db.categories`` table."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("category_name", "category_type", name="category_name"),
    )

    category_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    category_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    category_type: Mapped[str] = mapped_column(
        Enum(
            "INCOME",
            "EXPENSE",
            name="category_type",
            native_enum=True,
            validate_strings=True,
        ),
        nullable=False,
    )
