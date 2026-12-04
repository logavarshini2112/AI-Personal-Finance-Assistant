"""Service layer for Category CRUD operations."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models.category import Category
from app.schemas.category import CategoryCreate, CategoryType, CategoryUpdate

logger = get_logger(__name__)


class CategoryNotFoundError(Exception):
    """Raised when a category does not exist."""


class DuplicateCategoryError(Exception):
    """Raised when a category name/type pair already exists."""


class CategoryConflictError(Exception):
    """Raised when transactions prevent a category from being deleted."""


class CategoryIntegrityError(Exception):
    """Raised when an unexpected database integrity constraint fails."""


def _get_integrity_error_details(exc: IntegrityError) -> tuple[int | None, str]:
    """Extract DB driver error code and lowercase error text."""
    original = exc.orig
    error_text = str(original).lower() if original is not None else str(exc).lower()
    args = getattr(original, "args", ())
    db_code = args[0] if args and isinstance(args[0], int) else None
    return db_code, error_text


def _is_duplicate_category_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code == 1062:
        return "category_name" in error_text
    if "unique constraint failed" in error_text:
        return (
            "categories.category_name" in error_text
            and "categories.category_type" in error_text
        )
    return "duplicate entry" in error_text and "category_name" in error_text


def _is_foreign_key_error(exc: IntegrityError) -> bool:
    db_code, error_text = _get_integrity_error_details(exc)
    if db_code in (1217, 1451):
        return True
    return "foreign key constraint" in error_text


def _find_category_by_name_and_type(
    db: Session,
    category_name: str,
    category_type: CategoryType | str,
    exclude_category_id: int | None = None,
) -> Category | None:
    stmt = select(Category).where(
        Category.category_name == category_name,
        Category.category_type == category_type,
    )
    if exclude_category_id is not None:
        stmt = stmt.where(Category.category_id != exclude_category_id)
    return db.execute(stmt).scalar_one_or_none()


def get_category_by_id(db: Session, category_id: int) -> Category:
    """Fetch a category by its primary key."""
    category = db.get(Category, category_id)
    if category is None:
        raise CategoryNotFoundError(f"Category with id {category_id} was not found.")
    return category


def get_categories(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    category_type: CategoryType | None = None,
) -> list[Category]:
    """Return categories ordered by ID, optionally filtered by type."""
    stmt = (
        select(Category)
        .order_by(Category.category_id.asc())
        .offset(skip)
        .limit(limit)
    )
    if category_type is not None:
        stmt = stmt.where(Category.category_type == category_type)
    return list(db.execute(stmt).scalars().all())


def create_category(db: Session, payload: CategoryCreate) -> Category:
    """Create a category."""
    if (
        _find_category_by_name_and_type(
            db, payload.category_name, payload.category_type
        )
        is not None
    ):
        raise DuplicateCategoryError(
            "A category with this name and type already exists."
        )

    category = Category(
        category_name=payload.category_name,
        category_type=payload.category_type,
    )
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_category_error(exc):
            logger.warning("Duplicate category name/type IntegrityError.")
            raise DuplicateCategoryError(
                "A category with this name and type already exists."
            ) from exc
        logger.error(
            "Unexpected IntegrityError creating category: %s", type(exc).__name__
        )
        raise CategoryIntegrityError(
            "Unable to create category due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return category


def update_category(
    db: Session, category_id: int, payload: CategoryUpdate
) -> Category:
    """Update only supplied fields on a category."""
    category = get_category_by_id(db, category_id)
    category_name = (
        payload.category_name
        if "category_name" in payload.model_fields_set
        else category.category_name
    )
    category_type = (
        payload.category_type
        if "category_type" in payload.model_fields_set
        else category.category_type
    )
    if (
        _find_category_by_name_and_type(
            db,
            category_name,
            category_type,
            exclude_category_id=category_id,
        )
        is not None
    ):
        raise DuplicateCategoryError(
            "A category with this name and type already exists."
        )

    for field_name in ("category_name", "category_type"):
        if field_name in payload.model_fields_set:
            setattr(category, field_name, getattr(payload, field_name))

    try:
        db.commit()
        db.refresh(category)
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_category_error(exc):
            logger.warning(
                "Duplicate category name/type IntegrityError for category_id=%s",
                category_id,
            )
            raise DuplicateCategoryError(
                "A category with this name and type already exists."
            ) from exc
        logger.error(
            "Unexpected IntegrityError updating category_id=%s: %s",
            category_id,
            type(exc).__name__,
        )
        raise CategoryIntegrityError(
            "Unable to update category due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
    return category


def delete_category(db: Session, category_id: int) -> None:
    """Delete an unreferenced category."""
    category = get_category_by_id(db, category_id)
    db.delete(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_foreign_key_error(exc):
            logger.warning(
                "Foreign key IntegrityError deleting category_id=%s", category_id
            )
            raise CategoryConflictError(
                "Category cannot be deleted because transactions reference it."
            ) from exc
        logger.error(
            "Unexpected IntegrityError deleting category_id=%s: %s",
            category_id,
            type(exc).__name__,
        )
        raise CategoryIntegrityError(
            "Unable to delete category due to a data integrity constraint."
        ) from exc
    except SQLAlchemyError:
        db.rollback()
        raise
