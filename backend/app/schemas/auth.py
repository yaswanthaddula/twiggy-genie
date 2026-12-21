import re
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

DietLiteral = Literal["veg", "nonveg", "jain", "eggetarian"]


def _validate_password_strength(password: str) -> str:
    if (
        len(password) < 8
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"\d", password)
    ):
        raise ValueError(
            "Password must be at least 8 characters and include at least one letter and one number."
        )
    return password


def _clean_allergens(value: list[str] | None) -> list[str]:
    if value is None:
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = item.strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return cleaned


class RegisterRequest(BaseModel):
    """Payload for POST /api/auth/register."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    city: str = Field(default="", max_length=120)
    diet_preference: DietLiteral = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, gt=0, le=100000)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return _validate_password_strength(v)

    @field_validator("full_name", "city")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return _clean_allergens(v)


class RegisterResponse(BaseModel):
    """Response for POST /api/auth/register (pending email verification)."""

    message: str
    email: EmailStr
    verification_required: bool = True


class VerifyEmailRequest(BaseModel):
    """Payload for POST /api/auth/verify-email."""

    email: EmailStr
    otp: str = Field(..., pattern=r"^\d{6}$")


class EmailOnlyRequest(BaseModel):
    """Payload for resend-verification and forgot-password."""

    email: EmailStr


class VerifyResetOTPRequest(BaseModel):
    """Payload for POST /api/auth/verify-reset-otp."""

    email: EmailStr
    otp: str = Field(..., pattern=r"^\d{6}$")


class ResetPasswordRequest(BaseModel):
    """Payload for POST /api/auth/reset-password."""

    email: EmailStr
    otp: str = Field(..., pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class MessageResponse(BaseModel):
    """Generic message response."""

    message: str


class LoginRequest(BaseModel):
    """Payload for POST /api/auth/login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    """Payload for PUT /api/auth/profile."""

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=120)
    diet_preference: DietLiteral | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, gt=0, le=100000)

    @field_validator("full_name", "city", "phone", "address")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        return v.strip() if isinstance(v, str) else v

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _clean_allergens(v)


class UserProfileResponse(BaseModel):
    """Serialized user profile (never includes sensitive internal data)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    phone: str | None
    address: str | None
    city: str
    diet_preference: DietLiteral
    allergens: list[str]
    default_budget: int
    created_at: datetime
    updated_at: datetime


class UserResponse(BaseModel):
    """Serialized user account and profile (never includes hashed_password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    profile: UserProfileResponse


class TokenResponse(BaseModel):
    """JWT authentication response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class EvalTokenRequest(BaseModel):
    """Payload for POST /api/eval/token."""

    diet: DietLiteral
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1, max_length=120)
    budget: int = Field(..., gt=0, le=100000)

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("city must not be empty")
        return cleaned

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return _clean_allergens(v)


class EvalTokenResponse(BaseModel):
    """Response for POST /api/eval/token."""

    token: str
