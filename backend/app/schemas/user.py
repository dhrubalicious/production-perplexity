import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str | None = None
    role: str
    avatar_url: str | None = None
    is_active: bool
    is_verified: bool


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    avatar_url: HttpUrl | None = None

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value and (value.scheme != "https" or len(str(value)) > 500):
            raise ValueError("Use an HTTPS URL up to 500 characters.")
        return value
