"""Structured data pulled out of a page: recipe output, detected lists and schema.org data."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field, field_validator, model_validator

from backend.app.schemas.base import ApiModel

DatasetSource = Literal["recipe", "detected", "structured_data"]
DatasetValue = str | list[str] | None

# "text" reads visible text, "href"/"src" resolve to absolute URLs, anything else reads that attribute.
ATTRIBUTE_PATTERN = r"^(text|href|src|[a-zA-Z_:][-a-zA-Z0-9_:.]{0,60})$"


class RecipeField(ApiModel):
    name: str = Field(min_length=1, max_length=60)
    selector: str = Field(
        default="",
        max_length=500,
        description="CSS selector relative to each item. Leave empty to read the item itself.",
    )
    attribute: str = Field(default="text", pattern=ATTRIBUTE_PATTERN)
    multiple: bool = Field(default=False, description="Keep every match instead of only the first.")

    @field_validator("name", "selector", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RecipeSpec(ApiModel):
    """What to extract: one row per element matching ``item_selector``, one column per field."""

    name: str | None = Field(default=None, max_length=120)
    item_selector: str = Field(min_length=1, max_length=500)
    fields: list[RecipeField] = Field(min_length=1, max_length=30)

    @field_validator("item_selector", mode="before")
    @classmethod
    def _strip_selector(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _unique_field_names(self) -> RecipeSpec:
        ensure_unique_field_names(self.fields)
        return self


def ensure_unique_field_names(fields: list[RecipeField]) -> None:
    seen: set[str] = set()
    for field in fields:
        folded = field.name.casefold()
        if folded in seen:
            raise ValueError(f"Field names must be unique; '{field.name}' is used twice.")
        seen.add(folded)


class DatasetColumn(ApiModel):
    key: str
    label: str
    selector: str | None = None
    attribute: str = "text"
    multiple: bool = False


class Dataset(ApiModel):
    key: str = Field(description="Stable identifier, unique within one result.")
    label: str
    source: DatasetSource
    item_selector: str | None = None
    columns: list[DatasetColumn]
    rows: list[dict[str, DatasetValue]]
    total_rows: int = Field(description="Matching items before the row cap was applied.")
    errors: list[str] = Field(default_factory=list)


def slugify(value: str) -> str:
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", value)  # priceCurrency -> price_Currency
    slug = re.sub(r"[^a-z0-9]+", "_", spaced.casefold()).strip("_")
    return slug or "field"


def humanize(value: str) -> str:
    words = re.sub(r"[_\-.]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)).strip()
    return words[:1].upper() + words[1:] if words else value
