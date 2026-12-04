"""Pydantic schemas for the Category API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CategoryType = Literal["INCOME", "EXPENSE"]


class CategoryCreate(BaseModel):
    """Request payload for creating a category."""

    model_config = ConfigDict(extra="forbid")

    category_name: str = Field(..., max_length=100)
    category_type: CategoryType


class CategoryUpdate(BaseModel):
    """Request payload for partially updating a category."""

    model_config = ConfigDict(extra="forbid")

    category_name: str | None = Field(default=None, max_length=100)
    category_type: CategoryType | None = None

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "CategoryUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"'{field_name}' cannot be null.")
        return self


class CategoryResponse(BaseModel):
    """Public category representation."""

    model_config = ConfigDict(from_attributes=True)

    category_id: int
    category_name: str
    category_type: CategoryType
