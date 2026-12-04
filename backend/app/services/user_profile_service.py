"""Service layer for User Profile CRUD operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models.user_profile import UserProfile
from app.schemas.user_profile import UserProfileCreate, UserProfileUpdate
from app.services.user_service import UserNotFoundError, get_user_by_id

logger = get_logger(__name__)


class UserProfileNotFoundError(Exception):
    """Raised when a user does not have a profile yet."""


class DuplicateUserProfileError(Exception):
    """Raised when attempting to create a second profile for the same user."""


class UserProfileConflictError(Exception):
    """Raised when a profile cannot be deleted due to relational references."""


class UserProfileIntegrityError(Exception):
    """Raised when an unexpected database integrity constraint fails."""


def _get_integrity_error_details(exc: IntegrityError) -> tuple[int | None, str]:
    """Extract DB driver error code (if integer) and lowercase error text."""
    orig = exc.orig
    error_text = str(orig).lower() if orig is not None else str(exc).lower()
    args = getattr(orig, "args", ())
    db_code = args[0] if args and isinstance(args[0], int) else None
    return db_code, error_text


def _is_duplicate_user_profile_integrity_error(exc: IntegrityError) -> bool:
    """Return True only when an IntegrityError is caused by duplicate user_id."""
    db_code, error_text = _get_integrity_error_details(exc)

    if db_code == 1062:
        return "user_id" in error_text
    if "unique constraint failed" in error_text and "user_profiles.user_id" in error_text:
        return True
    return "duplicate entry" in error_text and "user_id" in error_text


def _is_missing_user_fk_integrity_error(exc: IntegrityError) -> bool:
    """Return True when an IntegrityError indicates the referenced user_id is missing."""
    db_code, error_text = _get_integrity_error_details(exc)

    # MySQL ER_NO_REFERENCED_ROW / ER_NO_REFERENCED_ROW_2 (1216, 1452)
    if db_code in (1216, 1452):
        return True
    return "foreign key constraint" in error_text


def _is_foreign_key_delete_integrity_error(exc: IntegrityError) -> bool:
    """Return True when a DELETE fails due to referencing child rows."""
    db_code, error_text = _get_integrity_error_details(exc)

    if db_code in (1217, 1451):
        return True
    return "foreign key constraint" in error_text


def _find_profile_by_user_id(db: Session, user_id: int) -> UserProfile | None:
    stmt = select(UserProfile).where(UserProfile.user_id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def create_user_profile(
    db: Session, user_id: int, payload: UserProfileCreate
) -> UserProfile:
    """Create a 1:1 profile for an existing user."""
    get_user_by_id(db, user_id)

    if _find_profile_by_user_id(db, user_id) is not None:
        raise DuplicateUserProfileError(
            f"Profile for user_id {user_id} already exists."
        )

    profile = UserProfile(
        user_id=user_id,
        age=payload.age,
        occupation=payload.occupation,
    )
    db.add(profile)
    try:
        db.commit()
        db.refresh(profile)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_user_profile_integrity_error(exc):
            logger.warning(
                "Duplicate profile IntegrityError for user_id=%s", user_id
            )
            raise DuplicateUserProfileError(
                f"Profile for user_id {user_id} already exists."
            ) from exc
        if _is_missing_user_fk_integrity_error(exc):
            logger.warning(
                "Missing user FK IntegrityError for user_id=%s", user_id
            )
            raise UserNotFoundError(f"User with id {user_id} was not found.") from exc
        logger.error(
            "Unexpected IntegrityError creating profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise UserProfileIntegrityError(
            "Unable to create user profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return profile


def get_user_profile_by_user_id(db: Session, user_id: int) -> UserProfile:
    """Fetch the profile for an existing user or raise NotFound."""
    get_user_by_id(db, user_id)

    profile = _find_profile_by_user_id(db, user_id)
    if profile is None:
        raise UserProfileNotFoundError(
            f"Profile for user_id {user_id} was not found."
        )
    return profile


def update_user_profile(
    db: Session, user_id: int, payload: UserProfileUpdate
) -> UserProfile:
    """Partially update an existing user's profile."""
    profile = get_user_profile_by_user_id(db, user_id)

    if "age" in payload.model_fields_set:
        profile.age = payload.age
    if "occupation" in payload.model_fields_set:
        profile.occupation = payload.occupation

    try:
        db.commit()
        db.refresh(profile)
    except IntegrityError as exc:
        db.rollback()
        logger.error(
            "Unexpected IntegrityError updating profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise UserProfileIntegrityError(
            "Unable to update user profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return profile


def delete_user_profile(db: Session, user_id: int) -> None:
    """Delete an existing user's profile."""
    profile = get_user_profile_by_user_id(db, user_id)
    db.delete(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_foreign_key_delete_integrity_error(exc):
            logger.warning(
                "Foreign key IntegrityError deleting profile for user_id=%s", user_id
            )
            raise UserProfileConflictError(
                "User profile cannot be deleted because related records exist."
            ) from exc
        logger.error(
            "Unexpected IntegrityError deleting profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise UserProfileIntegrityError(
            "Unable to delete user profile due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
