"""Nested User Profile CRUD API routes under ``/users/{user_id}/profile``."""

from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.schemas.user_profile import (
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
)
from app.services import user_profile_service
from app.services.user_profile_service import (
    DuplicateUserProfileError,
    UserProfileConflictError,
    UserProfileIntegrityError,
    UserProfileNotFoundError,
)
from app.services.user_service import UserNotFoundError

logger = get_logger(__name__)

router = APIRouter(prefix="/users/{user_id}/profile", tags=["User Profiles"])


@router.post(
    "",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a profile for a user",
)
def create_user_profile_endpoint(
    payload: UserProfileCreate,
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Create a 1:1 profile for ``user_id``."""
    try:
        profile = user_profile_service.create_user_profile(db, user_id, payload)
        return UserProfileResponse.model_validate(profile)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DuplicateUserProfileError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except UserProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error creating profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while creating user profile.",
        ) from exc


@router.get(
    "",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a user's profile",
)
def get_user_profile_endpoint(
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Retrieve the profile for ``user_id``."""
    try:
        profile = user_profile_service.get_user_profile_by_user_id(db, user_id)
        return UserProfileResponse.model_validate(profile)
    except (UserNotFoundError, UserProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error retrieving profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while retrieving user profile.",
        ) from exc


@router.patch(
    "",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Partially update a user's profile",
)
def update_user_profile_endpoint(
    payload: UserProfileUpdate,
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Partially update ``age`` and/or ``occupation`` for ``user_id``."""
    try:
        profile = user_profile_service.update_user_profile(db, user_id, payload)
        return UserProfileResponse.model_validate(profile)
    except (UserNotFoundError, UserProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except UserProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error updating profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while updating user profile.",
        ) from exc


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user's profile",
)
def delete_user_profile_endpoint(
    user_id: int = Path(..., ge=1, description="Target user ID"),
    db: Session = Depends(get_db),
) -> Response:
    """Delete the profile for ``user_id``."""
    try:
        user_profile_service.delete_user_profile(db, user_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except (UserNotFoundError, UserProfileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except UserProfileConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except UserProfileIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error deleting profile for user_id=%s: %s",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while deleting user profile.",
        ) from exc
