"""Pydantic schemas for the Transaction API."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TransactionType = Literal["INCOME", "EXPENSE"]


class TransactionCreate(BaseModel):
    """Request payload for creating a transaction."""

    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(..., ge=1)
    category_id: int | None = Field(default=None, ge=1)
    amount: Decimal = Field(..., gt=Decimal("0"), max_digits=12, decimal_places=2)
    transaction_type: TransactionType
    description: str | None = Field(default=None, max_length=255)
    transaction_date: date


class TransactionUpdate(BaseModel):
    """Request payload for partially updating a transaction."""

    model_config = ConfigDict(extra="forbid")

    user_id: int | None = Field(default=None, ge=1)
    category_id: int | None = Field(default=None, ge=1)
    amount: Decimal | None = Field(
        default=None,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
    )
    transaction_type: TransactionType | None = None
    description: str | None = Field(default=None, max_length=255)
    transaction_date: date | None = None

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "TransactionUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in (
            "user_id",
            "amount",
            "transaction_type",
            "transaction_date",
        ):
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"'{field_name}' cannot be null.")
        return self


class TransactionResponse(BaseModel):
    """Public transaction representation."""

    model_config = ConfigDict(from_attributes=True)

    transaction_id: int
    user_id: int
    category_id: int | None = None
    amount: Decimal
    transaction_type: TransactionType
    description: str | None = None
    transaction_date: date
