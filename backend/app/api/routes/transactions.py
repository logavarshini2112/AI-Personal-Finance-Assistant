"""Transaction CRUD API routes."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionType,
    TransactionUpdate,
)
from app.services import transaction_service
from app.services.transaction_service import (
    TransactionCategoryNotFoundError,
    TransactionCategoryTypeMismatchError,
    TransactionConflictError,
    TransactionIntegrityError,
    TransactionNotFoundError,
    TransactionUserNotFoundError,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a transaction",
)
def create_transaction_endpoint(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Create a transaction for an existing user."""
    try:
        transaction = transaction_service.create_transaction(db, payload)
        return TransactionResponse.model_validate(transaction)
    except TransactionUserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryTypeMismatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except TransactionIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error("Database error creating transaction: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating transaction.",
        ) from exc


@router.get(
    "",
    response_model=list[TransactionResponse],
    status_code=status.HTTP_200_OK,
    summary="List transactions",
)
def list_transactions_endpoint(
    user_id: int | None = Query(default=None, ge=1),
    category_id: int | None = Query(default=None, ge=1),
    transaction_type: TransactionType | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[TransactionResponse]:
    """Return transactions matching filters with pagination."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="date_from must not be later than date_to.",
        )
    try:
        transactions = transaction_service.get_transactions(
            db,
            user_id=user_id,
            category_id=category_id,
            transaction_type=transaction_type,
            date_from=date_from,
            date_to=date_to,
            skip=skip,
            limit=limit,
        )
        return [TransactionResponse.model_validate(item) for item in transactions]
    except SQLAlchemyError as exc:
        logger.error("Database error listing transactions: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while listing transactions.",
        ) from exc


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a transaction by ID",
)
def get_transaction_endpoint(
    transaction_id: int = Path(..., ge=1, description="Unique transaction ID"),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Retrieve a transaction by its ID."""
    try:
        transaction = transaction_service.get_transaction_by_id(db, transaction_id)
        return TransactionResponse.model_validate(transaction)
    except TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error retrieving transaction_id=%s: %s",
            transaction_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving transaction.",
        ) from exc


@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Partially update a transaction",
)
def update_transaction_endpoint(
    payload: TransactionUpdate,
    transaction_id: int = Path(..., ge=1, description="Unique transaction ID"),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Update supplied transaction fields."""
    try:
        transaction = transaction_service.update_transaction(
            db, transaction_id, payload
        )
        return TransactionResponse.model_validate(transaction)
    except TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionUserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionCategoryTypeMismatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except TransactionIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error updating transaction_id=%s: %s",
            transaction_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating transaction.",
        ) from exc


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a transaction",
)
def delete_transaction_endpoint(
    transaction_id: int = Path(..., ge=1, description="Unique transaction ID"),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an existing transaction."""
    try:
        transaction_service.delete_transaction(db, transaction_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except TransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except TransactionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except TransactionIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error(
            "Database error deleting transaction_id=%s: %s",
            transaction_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting transaction.",
        ) from exc
