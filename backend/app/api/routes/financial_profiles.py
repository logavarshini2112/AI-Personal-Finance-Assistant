"""Nested Financial Profile CRUD routes under ``/users/{user_id}/financial-profile``."""

from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.schemas.financial_profile import (
    FinancialProfileCreate,
    FinancialProfileResponse,
    FinancialProfileUpdate,
)
from app.services import financial_profile_service
from app.services.financial_profile_service import (
    DuplicateFinancialProfileError,
    FinancialProfileConflictError,
    FinancialProfileIntegrityError,
    FinancialProfileNotFoundError,
)
from app.services.user_service import UserNotFoundError

logger = get_logger(__name__)

router = APIRouter(
    prefix="/users/{user_id}/financial-profile",
    tags=["Financial Profiles"],
)


@router.post(
    "",
    response_model=FinancialProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a financial profile for a user",
)
def create_financial_profile_endpoint(
    payload: FinancialProfileCreate,
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> FinancialProfileResponse:
    """Create a 1:1 financial profile for ``user_id``."""
    try:
        financial_profile = financial_profile_service.create_financial_profile(
            db, user_id, payload
        )
        return FinancialProfileResponse.model_validate(financial_profile)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateFinancialProfileError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except FinancialProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error creating financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating financial profile.",
        ) from exc


@router.get(
    "",
    response_model=FinancialProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a user's financial profile",
)
def get_financial_profile_endpoint(
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> FinancialProfileResponse:
    """Retrieve the financial profile for ``user_id``."""
    try:
        financial_profile = (
            financial_profile_service.get_financial_profile_by_user_id(db, user_id)
        )
        return FinancialProfileResponse.model_validate(financial_profile)
    except (UserNotFoundError, FinancialProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error retrieving financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving financial profile.",
        ) from exc


@router.patch(
    "",
    response_model=FinancialProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Partially update a user's financial profile",
)
def update_financial_profile_endpoint(
    payload: FinancialProfileUpdate,
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> FinancialProfileResponse:
    """Partially update a user's financial profile."""
    try:
        financial_profile = financial_profile_service.update_financial_profile(
            db, user_id, payload
        )
        return FinancialProfileResponse.model_validate(financial_profile)
    except (UserNotFoundError, FinancialProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except FinancialProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error updating financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating financial profile.",
        ) from exc


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user's financial profile",
)
def delete_financial_profile_endpoint(
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> Response:
    """Delete the financial profile for ``user_id``."""
    try:
        financial_profile_service.delete_financial_profile(db, user_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (UserNotFoundError, FinancialProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except FinancialProfileConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except FinancialProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error deleting financial profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting financial profile.",
        ) from exc
