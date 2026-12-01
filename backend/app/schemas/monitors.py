from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, HttpUrl, field_validator

from backend.app.schemas.base import ApiModel
from backend.app.schemas.datasets import DatasetColumn, DatasetValue
from backend.app.schemas.scrape import PaginationMode

NotifyOn = Literal["changes", "every_run"]
RunStatus = Literal["running", "first", "changed", "unchanged", "failed"]

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class MonitorInput(ApiModel):
    name: str = Field(min_length=1, max_length=120)
    url: HttpUrl
    recipe_id: str | None = Field(default=None, max_length=36, description="Extract with this recipe.")
    pagination_mode: PaginationMode = "current"
    page_limit: int = Field(default=3, ge=1, le=10)
    enable_infinite_scroll: bool = True
    interval_minutes: int = Field(
        ge=1, le=10080, description="How often to check, from minutes up to a week."
    )
    enabled: bool = True
    key_field: str | None = Field(
        default=None,
        max_length=120,
        description="Column that identifies a row across checks. Chosen automatically when empty.",
    )
    notify_on: NotifyOn = "changes"
    webhook_url: HttpUrl | None = Field(
        default=None, description="Receives a POST for each alert. Slack and Discord webhooks are formatted."
    )
    email: str | None = Field(default=None, max_length=254, pattern=EMAIL_PATTERN)

    @field_validator("name", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("recipe_id", "key_field", "email", "webhook_url", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class MonitorResponse(MonitorInput):
    id: str
    recipe_name: str | None
    dataset_key: str | None
    next_run_at: datetime | None
    last_run_at: datetime | None
    last_change_at: datetime | None
    last_status: RunStatus | None
    consecutive_failures: int
    created_at: datetime
    updated_at: datetime


class MonitorListResponse(ApiModel):
    items: list[MonitorResponse]


class RunSummary(ApiModel):
    added: int = 0
    removed: int = 0
    changed: int = 0
    total: int = 0


class FieldChangeResponse(ApiModel):
    field: str
    label: str
    before: DatasetValue
    after: DatasetValue


class ChangedRowResponse(ApiModel):
    key: str
    row: dict[str, DatasetValue]
    fields: list[FieldChangeResponse]


class RunDiffResponse(ApiModel):
    dataset_label: str
    key_field: str | None
    columns: list[DatasetColumn]
    added: list[dict[str, DatasetValue]]
    removed: list[dict[str, DatasetValue]]
    changed: list[ChangedRowResponse]


class MonitorRunResponse(ApiModel):
    id: str
    monitor_id: str
    job_id: str | None
    result_id: str | None
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    summary: RunSummary | None
    diff: RunDiffResponse | None = Field(description="Present when the check found changes.")
    note: str | None = Field(default=None, description="Why a check started a new baseline, if it did.")
    error: str | None
    notification_status: Literal["sent", "failed", "skipped"] | None
    notification_error: str | None


class MonitorRunListResponse(ApiModel):
    items: list[MonitorRunResponse]
    next_cursor: str | None


class NotificationTestResponse(ApiModel):
    channels: dict[str, str] = Field(description="Outcome per channel: 'sent' or an error message.")
