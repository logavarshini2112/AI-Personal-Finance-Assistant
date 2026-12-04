"""Service layer for User CRUD operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.models.user import User
from app.schemas.user import UserCreate, UserUpdate

logger = get_logger(__name__)


class UserNotFoundError(Exception):
    """Raised when a user with the requested ID does not exist."""


class DuplicateEmailError(Exception):
    """Raised when attempting to register or assign an email that already exists."""


class UserConflictError(Exception):
    """Raised when a user cannot be deleted due to existing relational references."""


class UserIntegrityError(Exception):
    """Raised when an unexpected database integrity constraint fails."""


def _get_integrity_error_details(exc: IntegrityError) -> tuple[int | None, str]:
    """Extract DB driver error code (if integer) and lowercase error text."""
    orig = exc.orig
    error_text = str(orig).lower() if orig is not None else str(exc).lower()
    args = getattr(orig, "args", ())
    db_code = args[0] if args and isinstance(args[0], int) else None
    return db_code, error_text


def _is_duplicate_email_integrity_error(exc: IntegrityError) -> bool:
    """Return True only when an IntegrityError is caused by a duplicate email."""
    db_code, error_text = _get_integrity_error_details(exc)

    # MySQL ER_DUP_ENTRY (1062)
    if db_code == 1062:
        return "email" in error_text
    # SQLite unique violation
    if "unique constraint failed" in error_text and "users.email" in error_text:
        return True
    # Generic MySQL duplicate entry text fallback
    return "duplicate entry" in error_text and "email" in error_text


def _is_foreign_key_integrity_error(exc: IntegrityError) -> bool:
    """Return True when an IntegrityError is caused by a foreign-key constraint."""
    db_code, error_text = _get_integrity_error_details(exc)

    # MySQL ER_ROW_IS_REFERENCED / ER_ROW_IS_REFERENCED_2 (1217, 1451)
    if db_code in (1217, 1451):
        return True
    return "foreign key constraint" in error_text


def get_user_by_email(db: Session, email: str) -> User | None:
    """Fetch a user by normalized email address."""
    stmt = select(User).where(User.email == email.strip().lower())
    return db.execute(stmt).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: int) -> User:
    """Fetch a user by primary key or raise ``UserNotFoundError``."""
    user = db.get(User, user_id)
    if user is None:
        raise UserNotFoundError(f"User with id {user_id} was not found.")
    return user


def get_users(db: Session, skip: int = 0, limit: int = 50) -> list[User]:
    """Return a paginated list of users ordered by ``user_id``."""
    stmt = select(User).order_by(User.user_id.asc()).offset(skip).limit(limit)
    return list(db.execute(stmt).scalars().all())


def create_user(db: Session, payload: UserCreate) -> User:
    """Create a new user with an Argon2-hashed password."""
    normalized_email = str(payload.email).strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateEmailError("A user with this email already exists.")

    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_email_integrity_error(exc):
            logger.warning("Duplicate email IntegrityError while creating user.")
            raise DuplicateEmailError("A user with this email already exists.") from exc
        logger.error(
            "Unexpected IntegrityError while creating user: %s", type(exc).__name__
        )
        raise UserIntegrityError(
            "Unable to create user due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return user


def update_user(db: Session, user_id: int, payload: UserUpdate) -> User:
    """Partially update an existing user's profile fields or password."""
    user = get_user_by_id(db, user_id)

    if payload.email is not None:
        normalized_email = str(payload.email).strip().lower()
        if normalized_email != user.email:
            existing = get_user_by_email(db, normalized_email)
            if existing is not None and existing.user_id != user_id:
                raise DuplicateEmailError("A user with this email already exists.")
            user.email = normalized_email

    if payload.full_name is not None:
        user.full_name = payload.full_name

    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_email_integrity_error(exc):
            logger.warning(
                "Duplicate email IntegrityError while updating user_id=%s", user_id
            )
            raise DuplicateEmailError("A user with this email already exists.") from exc
        logger.error(
            "Unexpected IntegrityError while updating user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise UserIntegrityError(
            "Unable to update user due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return user


def delete_user(db: Session, user_id: int) -> None:
    """Delete an existing user by ID."""
    user = get_user_by_id(db, user_id)
    db.delete(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_foreign_key_integrity_error(exc):
            logger.warning(
                "Foreign key IntegrityError while deleting user_id=%s", user_id
            )
            raise UserConflictError(
                "User cannot be deleted because related records exist."
            ) from exc
        logger.error(
            "Unexpected IntegrityError while deleting user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise UserIntegrityError(
            "Unable to delete user due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
