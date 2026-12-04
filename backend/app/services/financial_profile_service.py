"""Service layer for Financial Profile CRUD operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models.financial_profile import FinancialProfile
from app.schemas.financial_profile import FinancialProfileCreate, FinancialProfileUpdate
from app.services.user_service import UserNotFoundError, get_user_by_id

logger = get_logger(__name__)


class FinancialProfileNotFoundError(Exception):
    """Raised when a user does not have a financial profile."""


class DuplicateFinancialProfileError(Exception):
    """Raised when a user already has a financial profile."""


class FinancialProfileConflictError(Exception):
    """Raised when related records prevent financial profile deletion."""


class FinancialProfileIntegrityError(Exception):
    """Raised when an unexpected database integrity constraint fails."""


def _get_integrity_error_details(exc: IntegrityError) -> tuple[int | None, str]:
    """Extract DB driver error code and lowercase error text."""
    original = exc.orig
    error_text = str(original).lower() if original is not None else str(exc).lower()
    args = getattr(original, "args", ())
    db_code = args[0] if args and isinstance(args[0], int) else None
    return db_code, error_text


def _is_duplicate_financial_profile_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code == 1062:
        return "user_id" in error_text
    if "unique constraint failed" in error_text:
        return "financial_profiles.user_id" in error_text
    return "duplicate entry" in error_text and "user_id" in error_text


def _is_missing_user_foreign_key_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code in (1216, 1452):
        return True
    return "foreign key constraint" in error_text


def _is_foreign_key_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code in (1217, 1451):
        return True
    return "foreign key constraint" in error_text


def _find_financial_profile_by_user_id(
    db: Session, user_id: int
) -> FinancialProfile | None:
    stmt = select(FinancialProfile).where(FinancialProfile.user_id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def create_financial_profile(
    db: Session, user_id: int, payload: FinancialProfileCreate
) -> FinancialProfile:
    """Create a financial profile for an existing user."""
    get_user_by_id(db, user_id)

    if _find_financial_profile_by_user_id(db, user_id) is not None:
        raise DuplicateFinancialProfileError(
            f"Financial profile for user_id {user_id} already exists."
        )

    financial_profile = FinancialProfile(
        user_id=user_id,
        monthly_income=payload.monthly_income,
        monthly_expenses=payload.monthly_expenses,
        currency=payload.currency,
        financial_goal=payload.financial_goal,
    )
    db.add(financial_profile)
    try:
        db.commit()
        db.refresh(financial_profile)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_financial_profile_error(exc):
            logger.warning(
                "Duplicate financial profile IntegrityError for user_id=%s", user_id
            )
            raise DuplicateFinancialProfileError(
                f"Financial profile for user_id {user_id} already exists."
            ) from exc
        if _is_missing_user_foreign_key_error(exc):
            logger.warning(
                "Missing user FK IntegrityError for user_id=%s", user_id
            )
            raise UserNotFoundError(f"User with id {user_id} was not found.") from exc
        logger.error(
            "Unexpected IntegrityError creating financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise FinancialProfileIntegrityError(
            "Unable to create financial profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return financial_profile


def get_financial_profile_by_user_id(
    db: Session, user_id: int
) -> FinancialProfile:
    """Fetch a financial profile for an existing user."""
    get_user_by_id(db, user_id)
    financial_profile = _find_financial_profile_by_user_id(db, user_id)
    if financial_profile is None:
        raise FinancialProfileNotFoundError(
            f"Financial profile for user_id {user_id} was not found."
        )
    return financial_profile


def update_financial_profile(
    db: Session, user_id: int, payload: FinancialProfileUpdate
) -> FinancialProfile:
    """Apply only supplied fields to an existing financial profile."""
    financial_profile = get_financial_profile_by_user_id(db, user_id)
    for field_name in (
        "monthly_income",
        "monthly_expenses",
        "currency",
        "financial_goal",
    ):
        if field_name in payload.model_fields_set:
            setattr(financial_profile, field_name, getattr(payload, field_name))

    try:
        db.commit()
        db.refresh(financial_profile)
    except IntegrityError as exc:
        db.rollback()
        logger.error(
            "IntegrityError updating financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise FinancialProfileIntegrityError(
            "Unable to update financial profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return financial_profile


def delete_financial_profile(db: Session, user_id: int) -> None:
    """Delete an existing financial profile."""
    financial_profile = get_financial_profile_by_user_id(db, user_id)
    db.delete(financial_profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_foreign_key_error(exc):
            logger.warning(
                "Foreign key IntegrityError deleting financial profile for user_id=%s",
                user_id,
            )
            raise FinancialProfileConflictError(
                "Financial profile cannot be deleted because related records exist."
            ) from exc
        logger.error(
            "IntegrityError deleting financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise FinancialProfileIntegrityError(
            "Unable to delete financial profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
