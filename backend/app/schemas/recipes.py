from __future__ import annotations

import re
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from backend.app.schemas.base import ApiModel
from backend.app.schemas.datasets import RecipeField, ensure_unique_field_names

HOST_PATTERN = r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$"


class RecipeInput(ApiModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    site: str | None = Field(
        default=None,
        max_length=253,
        description="Hostname the recipe is for, such as books.toscrape.com. Used for suggestions.",
    )
    item_selector: str = Field(min_length=1, max_length=500)
    fields: list[RecipeField] = Field(min_length=1, max_length=30)

    @field_validator("name", "description", "item_selector", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _unique_field_names(self) -> RecipeInput:
        ensure_unique_field_names(self.fields)
        return self

    @field_validator("site")
    @classmethod
    def _normalise_site(cls, value: str | None) -> str | None:
        if value is None:
            return None
        host = value.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        host = host.removeprefix("www.")
        if not host:
            return None
        if not re.match(HOST_PATTERN, host):
            raise ValueError("Enter a hostname such as books.toscrape.com.")
        return host


class RecipeResponse(RecipeInput):
    id: str
    created_at: datetime
    updated_at: datetime


class RecipeListResponse(ApiModel):
    items: list[RecipeResponse]


class RecipeTemplate(ApiModel):
    key: str
    name: str
    description: str
    item_selector: str
    fields: list[RecipeField]


class RecipeTemplateListResponse(ApiModel):
    items: list[RecipeTemplate]
