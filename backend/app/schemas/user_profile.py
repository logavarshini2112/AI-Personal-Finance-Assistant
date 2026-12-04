"""Pydantic schemas for User Profile API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_occupation(value: object) -> object:
    """Trim whitespace from occupation and convert empty/blank strings to None."""
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else None
    return value


class UserProfileCreate(BaseModel):
    """Request payload for creating a user's profile."""

    model_config = ConfigDict(extra="forbid")

    age: int | None = Field(default=None, ge=13, le=120)
    occupation: str | None = Field(default=None, max_length=100)

    @field_validator("occupation", mode="before")
    @classmethod
    def normalize_occupation(cls, value: object) -> object:
        return _normalize_occupation(value)


class UserProfileUpdate(BaseModel):
    """Request payload for partially updating a user's profile (PATCH)."""

    model_config = ConfigDict(extra="forbid")

    age: int | None = Field(default=None, ge=13, le=120)
    occupation: str | None = Field(default=None, max_length=100)

    @field_validator("occupation", mode="before")
    @classmethod
    def normalize_occupation(cls, value: object) -> object:
        return _normalize_occupation(value)

    @model_validator(mode="after")
    def validate_non_empty_patch(self) -> "UserProfileUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        return self


class UserProfileResponse(BaseModel):
    """Public user profile representation."""

    model_config = ConfigDict(from_attributes=True)

    profile_id: int
    user_id: int
    age: int | None = None
    occupation: str | None = None
    updated_at: datetime | None = None
