from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from backend.app.schemas.base import ApiModel
from backend.app.schemas.monitors import EMAIL_PATTERN
from backend.app.services.auth import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH


class _EmailMixin(ApiModel):
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)

    @field_validator("email", mode="before")
    @classmethod
    def _normalise(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class RegisterRequest(_EmailMixin):
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    name: str = Field(default="", max_length=120)


class LoginRequest(_EmailMixin):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class UserResponse(ApiModel):
    id: str
    email: str
    name: str
    has_password: bool
    github_linked: bool
    created_at: datetime


class MeResponse(ApiModel):
    user: UserResponse
    auth: Literal["session", "api_key"]


class AuthProviders(ApiModel):
    password: bool = True
    registration: bool
    github: bool


class UpdateProfileRequest(ApiModel):
    name: str = Field(max_length=120)


class ChangePasswordRequest(ApiModel):
    current_password: str | None = Field(default=None, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class DeleteAccountRequest(ApiModel):
    confirm_email: str = Field(max_length=254, description="Type the account's email to confirm.")
    password: str | None = Field(default=None, max_length=MAX_PASSWORD_LENGTH)


class ApiKeyCreateRequest(ApiModel):
    name: str = Field(min_length=1, max_length=80)


class ApiKeyResponse(ApiModel):
    id: str
    name: str
    prefix: str = Field(description="The first characters of the key, to tell keys apart.")
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreatedResponse(ApiKeyResponse):
    key: str = Field(description="The full key. It is shown only once.")


class ApiKeyListResponse(ApiModel):
    items: list[ApiKeyResponse]


class UsageResponse(ApiModel):
    scrapes_today: int
    daily_scrape_quota: int
    monitors: int
    max_monitors: int
    recipes: int
    max_recipes: int
