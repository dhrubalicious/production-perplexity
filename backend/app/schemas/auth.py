from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.schemas.user import UserResponse as UserResponse


def check_password(value: str) -> str:
    if len(set(value.strip())) < 2 or value.casefold() in {"password12345678", "123456789012345", "qwertyuiop12345"}:
        raise ValueError("Choose a less predictable password.")
    return value


NewPassword = Annotated[str, Field(min_length=15, max_length=128), AfterValidator(check_password)]
EmailCredential = Annotated[str, Field(min_length=32, max_length=256, pattern=r"^[a-zA-Z0-9_-]+$")]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: NewPassword
    full_name: str | None = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyEmailRequest(BaseModel):
    token: EmailCredential


class ResetPasswordRequest(VerifyEmailRequest):
    new_password: NewPassword


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: NewPassword
