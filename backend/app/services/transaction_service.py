"""Service layer for Transaction CRUD operations."""

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.db.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionType,
    TransactionUpdate,
)

logger = get_logger(__name__)


class TransactionNotFoundError(Exception):
    """Raised when a transaction does not exist."""


class TransactionUserNotFoundError(Exception):
    """Raised when a referenced user does not exist."""


class TransactionCategoryNotFoundError(Exception):
    """Raised when a referenced category does not exist."""


class TransactionCategoryTypeMismatchError(Exception):
    """Raised when the category type differs from the transaction type."""


class TransactionConflictError(Exception):
    """Raised when related records prevent a transaction from being deleted."""


class TransactionIntegrityError(Exception):
    """Raised when an unexpected database integrity constraint fails."""


def _get_integrity_error_details(exc: IntegrityError) -> tuple[int | None, str]:
    """Extract DB driver error code and lowercase error text."""
    original = exc.orig
    error_text = str(original).lower() if original is not None else str(exc).lower()
    args = getattr(original, "args", ())
    db_code = args[0] if args and isinstance(args[0], int) else None
    return db_code, error_text


def _is_foreign_key_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code in (1217, 1451):
        return True
    return "foreign key constraint" in error_text


def _validate_references(
    db: Session,
    user_id: int,
    category_id: int | None,
    transaction_type: TransactionType | str,
) -> None:
    if db.get(User, user_id) is None:
        raise TransactionUserNotFoundError(
            f"User with id {user_id} was not found."
        )

    if category_id is None:
        return

    category = db.get(Category, category_id)
    if category is None:
        raise TransactionCategoryNotFoundError(
            f"Category with id {category_id} was not found."
        )
    if category.category_type != transaction_type:
        raise TransactionCategoryTypeMismatchError(
            "Category type must match transaction type."
        )


def get_transaction_by_id(db: Session, transaction_id: int) -> Transaction:
    """Fetch a transaction by its primary key."""
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise TransactionNotFoundError(
            f"Transaction with id {transaction_id} was not found."
        )
    return transaction


def get_transactions(
    db: Session,
    *,
    user_id: int | None = None,
    category_id: int | None = None,
    transaction_type: TransactionType | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[Transaction]:
    """Return transactions matching optional filters, ordered by ID."""
    stmt = select(Transaction)
    if user_id is not None:
        stmt = stmt.where(Transaction.user_id == user_id)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    if transaction_type is not None:
        stmt = stmt.where(Transaction.transaction_type == transaction_type)
    if date_from is not None:
        stmt = stmt.where(Transaction.transaction_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Transaction.transaction_date <= date_to)
    stmt = stmt.order_by(Transaction.transaction_id.asc()).offset(skip).limit(limit)
    return list(db.execute(stmt).scalars().all())


def create_transaction(db: Session, payload: TransactionCreate) -> Transaction:
    """Create a transaction after validating its user/category references."""
    _validate_references(
        db,
        payload.user_id,
        payload.category_id,
        payload.transaction_type,
    )
    transaction = Transaction(
        user_id=payload.user_id,
        category_id=payload.category_id,
        amount=payload.amount,
        transaction_type=payload.transaction_type,
        description=payload.description,
        transaction_date=payload.transaction_date,
    )
    db.add(transaction)
    try:
        db.commit()
        db.refresh(transaction)
    except IntegrityError as exc:
        db.rollback()
        logger.error(
            "IntegrityError creating transaction for user_id=%s: %s",
            payload.user_id,
            type(exc).__name__,
        )
        raise TransactionIntegrityError(
            "Unable to create transaction due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return transaction


def update_transaction(
    db: Session, transaction_id: int, payload: TransactionUpdate
) -> Transaction:
    """Apply supplied transaction fields and validate the resulting state."""
    transaction = get_transaction_by_id(db, transaction_id)
    final_values: dict[str, Any] = {
        "user_id": transaction.user_id,
        "category_id": transaction.category_id,
        "transaction_type": transaction.transaction_type,
    }
    for field_name in payload.model_fields_set:
        final_values[field_name] = getattr(payload, field_name)

    _validate_references(
        db,
        final_values["user_id"],
        final_values["category_id"],
        final_values["transaction_type"],
    )

    for field_name in payload.model_fields_set:
        setattr(transaction, field_name, getattr(payload, field_name))

    try:
        db.commit()
        db.refresh(transaction)
    except IntegrityError as exc:
        db.rollback()
        logger.error(
            "IntegrityError updating transaction_id=%s: %s",
            transaction_id,
            type(exc).__name__,
        )
        raise TransactionIntegrityError(
            "Unable to update transaction due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return transaction


def delete_transaction(db: Session, transaction_id: int) -> None:
    """Delete an existing transaction."""
    transaction = get_transaction_by_id(db, transaction_id)
    db.delete(transaction)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_foreign_key_error(exc):
            logger.warning(
                "Foreign key IntegrityError deleting transaction_id=%s",
                transaction_id,
            )
            raise TransactionConflictError(
                "Transaction cannot be deleted because related records exist."
            ) from exc
        logger.error(
            "IntegrityError deleting transaction_id=%s: %s",
            transaction_id,
            type(exc).__name__,
        )
        raise TransactionIntegrityError(
            "Unable to delete transaction due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
