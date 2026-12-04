"""Category CRUD API routes."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    CategoryType,
    CategoryUpdate,
)
from app.services import category_service
from app.services.category_service import (
    CategoryConflictError,
    CategoryIntegrityError,
    CategoryNotFoundError,
    DuplicateCategoryError,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category",
)
def create_category_endpoint(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Create a category with a unique name/type pair."""
    try:
        category = category_service.create_category(db, payload)
        return CategoryResponse.model_validate(category)
    except DuplicateCategoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except CategoryIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error("Database error creating category: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating category.",
        ) from exc


@router.get(
    "",
    response_model=list[CategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List categories",
)
def list_categories_endpoint(
    skip: int = Query(default=0, ge=0, description="Number of categories to skip"),
    limit: int = Query(
        default=50, ge=1, le=100, description="Maximum number of categories to return"
    ),
    category_type: CategoryType | None = Query(
        default=None,
        description="Filter by INCOME or EXPENSE",
    ),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """Return a paginated, optionally filtered list of categories."""
    try:
        categories = category_service.get_categories(
            db,
            skip=skip,
            limit=limit,
            category_type=category_type,
        )
        return [CategoryResponse.model_validate(item) for item in categories]
    except SQLAlchemyError as exc:
        logger.error("Database error listing categories: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while listing categories.",
        ) from exc


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a category by ID",
)
def get_category_endpoint(
    category_id: int = Path(..., ge=1, description="Unique category ID"),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Retrieve a category by ``category_id``."""
    try:
        category = category_service.get_category_by_id(db, category_id)
        return CategoryResponse.model_validate(category)
    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error retrieving category_id=%s: %s",
            category_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving category.",
        ) from exc


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Partially update a category",
)
def update_category_endpoint(
    payload: CategoryUpdate,
    category_id: int = Path(..., ge=1, description="Unique category ID"),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    """Update supplied category fields."""
    try:
        category = category_service.update_category(db, category_id, payload)
        return CategoryResponse.model_validate(category)
    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateCategoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except CategoryIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error updating category_id=%s: %s",
            category_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating category.",
        ) from exc


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a category",
)
def delete_category_endpoint(
    category_id: int = Path(..., ge=1, description="Unique category ID"),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a category not referenced by transactions."""
    try:
        category_service.delete_category(db, category_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except CategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CategoryConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except CategoryIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error deleting category_id=%s: %s",
            category_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting category.",
        ) from exc
