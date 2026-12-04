"""Pydantic schemas for the Financial Profile API."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_NON_NEGATIVE_AMOUNT = Decimal("0")
_DEFAULT_AMOUNT = Decimal("0.00")


def _normalize_financial_goal(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else None
    return value


class FinancialProfileCreate(BaseModel):
    """Request payload for creating a user's financial profile."""

    model_config = ConfigDict(extra="forbid")

    monthly_income: Decimal = Field(
        default=_DEFAULT_AMOUNT,
        ge=_NON_NEGATIVE_AMOUNT,
        max_digits=12,
        decimal_places=2,
    )
    monthly_expenses: Decimal = Field(
        default=_DEFAULT_AMOUNT,
        ge=_NON_NEGATIVE_AMOUNT,
        max_digits=12,
        decimal_places=2,
    )
    currency: str = Field(default="INR", max_length=10)
    financial_goal: str | None = Field(default=None, max_length=255)

    @field_validator("financial_goal", mode="before")
    @classmethod
    def normalize_financial_goal(cls, value: object) -> object:
        return _normalize_financial_goal(value)


class FinancialProfileUpdate(BaseModel):
    """Request payload for partially updating a financial profile."""

    model_config = ConfigDict(extra="forbid")

    monthly_income: Decimal | None = Field(
        default=None,
        ge=_NON_NEGATIVE_AMOUNT,
        max_digits=12,
        decimal_places=2,
    )
    monthly_expenses: Decimal | None = Field(
        default=None,
        ge=_NON_NEGATIVE_AMOUNT,
        max_digits=12,
        decimal_places=2,
    )
    currency: str | None = Field(default=None, max_length=10)
    financial_goal: str | None = Field(default=None, max_length=255)

    @field_validator("financial_goal", mode="before")
    @classmethod
    def normalize_financial_goal(cls, value: object) -> object:
        return _normalize_financial_goal(value)

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "FinancialProfileUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in ("monthly_income", "monthly_expenses", "currency"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"'{field_name}' cannot be null.")
        return self


class FinancialProfileResponse(BaseModel):
    """Public financial profile representation."""

    model_config = ConfigDict(from_attributes=True)

    financial_id: int
    user_id: int
    monthly_income: Decimal
    monthly_expenses: Decimal
    currency: str
    financial_goal: str | None = None
