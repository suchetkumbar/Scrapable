"""Database access for monitors and their runs, including scheduling and change detection."""

from __future__ import annotations

import base64
import binascii
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import Settings
from backend.app.db.base import utcnow
from backend.app.db.models import Monitor, MonitorRun, Recipe, ScrapeJob, ScrapeResult
from backend.app.repositories import recipes as recipe_repo
from backend.app.schemas.datasets import Dataset, DatasetColumn
from backend.app.schemas.monitors import (
    ChangedRowResponse,
    FieldChangeResponse,
    MonitorInput,
    MonitorResponse,
    MonitorRunResponse,
    RunDiffResponse,
    RunSummary,
)
from backend.app.schemas.scrape import ScrapeRequest, ScrapeResponse
from backend.app.services.diff import TableDiff, diff_rows, summary, watched_dataset
from backend.app.services.notifications import PREVIEW_ITEMS, Alert
from backend.app.services.scraper import requested_page_target

FAILURE_ALERT_AT = 3


class MonitorBusyError(Exception):
    """A check is already running for this monitor."""


class InvalidCursorError(ValueError):
    pass


@dataclass
class PendingAlert:
    run_id: str
    alert: Alert
    webhook_url: str | None
    email: str | None


# CRUD -------------------------------------------------------------------------------


async def list_monitors(session: AsyncSession, *, owner_id: str) -> list[Monitor]:
    return list(
        (
            await session.scalars(
                select(Monitor).where(Monitor.owner_id == owner_id).order_by(Monitor.created_at.desc())
            )
        ).all()
    )


async def count_monitors(session: AsyncSession, *, owner_id: str) -> int:
    return int(
        await session.scalar(select(func.count()).select_from(Monitor).where(Monitor.owner_id == owner_id))
        or 0
    )


async def get_monitor(
    session: AsyncSession, monitor_id: str, *, owner_id: str | None = None
) -> Monitor | None:
    monitor = await session.scalar(
        select(Monitor).where(Monitor.id == monitor_id).execution_options(populate_existing=True)
    )
    if monitor is not None and owner_id is not None and monitor.owner_id != owner_id:
        return None
    return monitor


async def create_monitor(
    session: AsyncSession, data: MonitorInput, *, owner_id: str | None = None
) -> Monitor:
    monitor = Monitor(**_columns(data), owner_id=owner_id, next_run_at=utcnow() if data.enabled else None)
    session.add(monitor)
    await session.commit()
    return monitor


async def update_monitor(session: AsyncSession, monitor: Monitor, data: MonitorInput) -> Monitor:
    tracked_changed = (
        monitor.url != str(data.url)
        or monitor.recipe_id != data.recipe_id
        or monitor.options != _options(data)
    )
    was_enabled = monitor.enabled
    interval_changed = monitor.interval_minutes != data.interval_minutes
    for key, value in _columns(data).items():
        setattr(monitor, key, value)
    if tracked_changed:
        monitor.dataset_key = None  # A different page or recipe: let the next check pick the table again.
    if not data.enabled:
        monitor.next_run_at = None
    elif not was_enabled or interval_changed or monitor.next_run_at is None:
        monitor.next_run_at = (
            utcnow() if not was_enabled else utcnow() + timedelta(minutes=data.interval_minutes)
        )
        monitor.consecutive_failures = 0
    await session.commit()
    await session.refresh(monitor)
    return monitor


async def delete_monitor(session: AsyncSession, monitor: Monitor) -> None:
    monitor_id = monitor.id
    await session.execute(delete(MonitorRun).where(MonitorRun.monitor_id == monitor_id))
    await session.delete(monitor)
    await session.commit()


def _options(data: MonitorInput) -> dict[str, Any]:
    return {
        "pagination_mode": data.pagination_mode,
        "page_limit": data.page_limit,
        "enable_infinite_scroll": data.enable_infinite_scroll,
    }


def _columns(data: MonitorInput) -> dict[str, Any]:
    return {
        "name": data.name,
        "url": str(data.url),
        "recipe_id": data.recipe_id,
        "options": _options(data),
        "interval_minutes": data.interval_minutes,
        "enabled": data.enabled,
        "key_field": data.key_field,
        "notify_on": data.notify_on,
        "webhook_url": str(data.webhook_url) if data.webhook_url else None,
        "email": data.email,
    }


async def to_response(session: AsyncSession, monitor: Monitor) -> MonitorResponse:
    recipe_name = None
    if monitor.recipe_id:
        recipe_name = await session.scalar(select(Recipe.name).where(Recipe.id == monitor.recipe_id))
    return MonitorResponse(
        id=monitor.id,
        name=monitor.name,
        url=monitor.url,
        recipe_id=monitor.recipe_id,
        recipe_name=recipe_name,
        pagination_mode=monitor.options.get("pagination_mode", "current"),
        page_limit=monitor.options.get("page_limit", 3),
        enable_infinite_scroll=monitor.options.get("enable_infinite_scroll", True),
        interval_minutes=monitor.interval_minutes,
        enabled=monitor.enabled,
        key_field=monitor.key_field,
        dataset_key=monitor.dataset_key,
        notify_on=monitor.notify_on,
        webhook_url=monitor.webhook_url,
        email=monitor.email,
        next_run_at=monitor.next_run_at,
        last_run_at=monitor.last_run_at,
        last_change_at=monitor.last_change_at,
        last_status=monitor.last_status,
        consecutive_failures=monitor.consecutive_failures,
        created_at=monitor.created_at,
        updated_at=monitor.updated_at,
    )


# Scheduling -------------------------------------------------------------------------


async def claim_due(session: AsyncSession, *, now: datetime | None = None, limit: int = 20) -> list[str]:
    """Start a check for every enabled monitor that is due. Returns the new job ids.

    Each monitor's next_run_at is advanced with a conditional UPDATE, so concurrent schedulers
    never start the same check twice. A monitor whose previous check is still running is skipped.
    """
    now = now or utcnow()
    due = (
        await session.scalars(
            select(Monitor)
            .where(Monitor.enabled.is_(True), Monitor.next_run_at.is_not(None), Monitor.next_run_at <= now)
            .order_by(Monitor.next_run_at)
            .limit(limit)
        )
    ).all()

    job_ids: list[str] = []
    for monitor in due:
        scheduled = monitor.next_run_at
        assert scheduled is not None
        claimed = await session.execute(
            update(Monitor)
            .where(Monitor.id == monitor.id, Monitor.next_run_at == scheduled)
            .values(next_run_at=_next_run(scheduled, monitor.interval_minutes, now))
        )
        await session.commit()
        if int(getattr(claimed, "rowcount", 0) or 0) != 1:
            continue
        try:
            job_ids.append(await start_run(session, monitor.id))
        except MonitorBusyError:
            continue
    return job_ids


def _next_run(scheduled: datetime, interval_minutes: int, now: datetime) -> datetime:
    """Keep a steady cadence, but skip missed slots (after downtime) instead of catching up."""
    step = timedelta(minutes=interval_minutes)
    following = scheduled + step
    return following if following > now else now + step


async def start_run(session: AsyncSession, monitor_id: str) -> str:
    """Queue a scrape for this monitor and record the run. Returns the job id."""
    monitor = await get_monitor(session, monitor_id)
    if monitor is None:
        raise LookupError(monitor_id)
    if await _has_active_run(session, monitor.id):
        raise MonitorBusyError(monitor.id)

    recipe = await recipe_repo.get_recipe(session, monitor.recipe_id) if monitor.recipe_id else None
    request = ScrapeRequest(
        url=monitor.url,
        pagination_mode=monitor.options.get("pagination_mode", "current"),
        page_limit=monitor.options.get("page_limit", 3),
        enable_infinite_scroll=monitor.options.get("enable_infinite_scroll", True),
        max_items=250,
        recipe_id=recipe.id if recipe else None,
        recipe=recipe_repo.to_spec(recipe) if recipe else None,
    )
    run = MonitorRun(monitor_id=monitor.id)
    session.add(run)
    await session.flush()

    job = ScrapeJob(
        owner_id=monitor.owner_id,
        client_id=f"monitor:{monitor.id}",
        url=str(request.url),
        options={
            **request.model_dump(mode="json", by_alias=False),
            "monitor_id": monitor.id,
            "monitor_run_id": run.id,
        },
        pages_target=requested_page_target(request.pagination_mode, request.page_limit),
    )
    session.add(job)
    await session.flush()
    run.job_id = job.id
    await session.commit()
    return job.id


async def _has_active_run(session: AsyncSession, monitor_id: str) -> bool:
    """True while a check is genuinely in progress. Runs whose job finished or vanished without
    reporting back (for example after a crash) are closed here so the monitor isn't stuck."""
    running = (
        await session.scalars(
            select(MonitorRun).where(MonitorRun.monitor_id == monitor_id, MonitorRun.status == "running")
        )
    ).all()
    busy = False
    for run in running:
        state = (
            await session.scalar(select(ScrapeJob.state).where(ScrapeJob.id == run.job_id))
            if run.job_id
            else None
        )
        if state in {"queued", "running"}:
            busy = True
            continue
        run.status = "failed"
        run.finished_at = utcnow()
        run.error = "The check was interrupted before it finished."
    await session.commit()
    return busy


# Finishing runs ---------------------------------------------------------------------


async def finish_run(
    session: AsyncSession,
    run_id: str,
    *,
    response: ScrapeResponse,
    result_id: str,
    settings: Settings,
) -> PendingAlert | None:
    run = await session.get(MonitorRun, run_id)
    monitor = await get_monitor(session, run.monitor_id) if run else None
    if run is None or monitor is None:
        return None

    dataset = watched_dataset(response, monitor.dataset_key)
    previous = await session.scalar(
        select(MonitorRun)
        .where(MonitorRun.monitor_id == monitor.id, MonitorRun.id != run.id, MonitorRun.snapshot.is_not(None))
        .order_by(MonitorRun.started_at.desc())
        .limit(1)
    )

    now = utcnow()
    note: str | None = None
    table_diff: TableDiff | None = None
    if previous is None or previous.snapshot is None:
        status = "first"
        note = "First check: this is the baseline future checks are compared against."
    elif previous.snapshot.get("key") != dataset.key:
        status = "first"
        note = (
            f'The tracked table changed from "{previous.snapshot.get("label")}" to "{dataset.label}", '
            "so this check starts a new baseline."
        )
    else:
        table_diff = diff_rows(
            previous.snapshot.get("rows", []), dataset.rows, dataset.columns, monitor.key_field
        )
        status = "changed" if table_diff.has_changes else "unchanged"

    run.status = status
    run.finished_at = now
    run.result_id = result_id
    run.snapshot = _snapshot(dataset)
    run.diff = _store_diff(table_diff, dataset) if table_diff and table_diff.has_changes else None
    counts = table_diff.counts if table_diff else {"added": 0, "removed": 0, "changed": 0}
    run.summary = {**counts, "total": len(dataset.rows), "note": note}

    monitor.dataset_key = dataset.key
    monitor.last_run_at = now
    monitor.last_status = status
    monitor.consecutive_failures = 0
    if status == "changed":
        monitor.last_change_at = now
    await session.commit()
    await _prune_results(session, monitor.id, settings.monitor_results_kept)

    notify = status == "changed" or monitor.notify_on == "every_run"
    if not notify or not (monitor.webhook_url or monitor.email):
        await _set_notification(session, run.id, "skipped", None)
        return None

    headline = (
        f"{monitor.name}: {summary(table_diff)}"
        if status == "changed" and table_diff
        else f"{monitor.name}: checked, {'baseline recorded' if status == 'first' else 'no changes'}"
    )
    return PendingAlert(
        run_id=run.id,
        alert=Alert(
            event="monitor.changed" if status == "changed" else "monitor.checked",
            monitor_id=monitor.id,
            monitor_name=monitor.name,
            page_url=monitor.url,
            monitor_link=_link(settings, f"/monitors/{monitor.id}"),
            headline=headline,
            summary={**counts, "total": len(dataset.rows)},
            result_link=_link(settings, f"/r/{result_id}"),
            preview=_preview(table_diff, dataset) if table_diff else [],
        ),
        webhook_url=monitor.webhook_url,
        email=monitor.email,
    )


async def fail_run(
    session: AsyncSession, run_id: str, *, error: str, cancelled: bool, settings: Settings
) -> PendingAlert | None:
    run = await session.get(MonitorRun, run_id)
    monitor = await get_monitor(session, run.monitor_id) if run else None
    if run is None or monitor is None:
        return None

    now = utcnow()
    run.status = "failed"
    run.finished_at = now
    run.error = "The check was cancelled." if cancelled else error
    monitor.last_run_at = now
    monitor.last_status = "failed"
    if not cancelled:
        monitor.consecutive_failures += 1

    paused = monitor.consecutive_failures >= settings.monitor_max_failures and monitor.enabled
    if paused:
        monitor.enabled = False
        monitor.next_run_at = None
    await session.commit()

    alert_now = not cancelled and (paused or monitor.consecutive_failures == FAILURE_ALERT_AT)
    if not alert_now or not (monitor.webhook_url or monitor.email):
        await _set_notification(session, run.id, "skipped", None)
        return None

    headline = (
        f"{monitor.name}: paused after {monitor.consecutive_failures} failed checks"
        if paused
        else f"{monitor.name}: the last {monitor.consecutive_failures} checks failed"
    )
    return PendingAlert(
        run_id=run.id,
        alert=Alert(
            event="monitor.paused" if paused else "monitor.failing",
            monitor_id=monitor.id,
            monitor_name=monitor.name,
            page_url=monitor.url,
            monitor_link=_link(settings, f"/monitors/{monitor.id}"),
            headline=headline,
            error=run.error,
        ),
        webhook_url=monitor.webhook_url,
        email=monitor.email,
    )


async def record_notification(session: AsyncSession, run_id: str, outcomes: dict[str, str]) -> None:
    failures = [f"{channel}: {outcome}" for channel, outcome in outcomes.items() if outcome != "sent"]
    await _set_notification(session, run_id, "failed" if failures else "sent", "; ".join(failures) or None)


async def _set_notification(session: AsyncSession, run_id: str, status: str, error: str | None) -> None:
    await session.execute(
        update(MonitorRun)
        .where(MonitorRun.id == run_id)
        .values(notification_status=status, notification_error=error)
    )
    await session.commit()


async def _prune_results(session: AsyncSession, monitor_id: str, keep: int) -> None:
    """Keep the newest results per monitor; runs keep their snapshot and diff regardless."""
    stale = (
        await session.scalars(
            select(ScrapeResult.job_id)
            .where(ScrapeResult.monitor_id == monitor_id)
            .order_by(ScrapeResult.created_at.desc())
            .offset(keep)
        )
    ).all()
    if stale:
        await session.execute(delete(ScrapeResult).where(ScrapeResult.job_id.in_(stale)))
        await session.execute(delete(ScrapeJob).where(ScrapeJob.id.in_(stale)))
        await session.commit()


def _snapshot(dataset: Dataset) -> dict[str, Any]:
    return {
        "key": dataset.key,
        "label": dataset.label,
        "columns": [column.model_dump(mode="json", by_alias=False) for column in dataset.columns],
        "rows": dataset.rows,
    }


def _store_diff(diff: TableDiff, dataset: Dataset) -> dict[str, Any]:
    return {
        "dataset_label": dataset.label,
        "key_field": diff.key_field,
        "columns": [column.model_dump(mode="json", by_alias=False) for column in diff.columns],
        "added": diff.added,
        "removed": diff.removed,
        "changed": [
            {
                "key": change.key,
                "row": change.row,
                "fields": [
                    {"field": item.field, "before": item.before, "after": item.after}
                    for item in change.fields
                ],
            }
            for change in diff.changed
        ],
    }


def _preview(diff: TableDiff, dataset: Dataset) -> list[str]:
    labels = {column.key: column.label for column in dataset.columns}
    describe = _row_label(dataset.columns, diff.key_field)
    lines = [f"Added: {describe(row)}" for row in diff.added[:PREVIEW_ITEMS]]
    lines += [f"Removed: {describe(row)}" for row in diff.removed[:PREVIEW_ITEMS]]
    for change in diff.changed[:PREVIEW_ITEMS]:
        fields = ", ".join(
            f"{labels.get(f.field, f.field)} {_short(f.before)} -> {_short(f.after)}"
            for f in change.fields[:3]
        )
        lines.append(f"Changed: {describe(change.row)} ({fields})")
    return lines[: PREVIEW_ITEMS * 2]


def _row_label(columns: list[DatasetColumn], key_field: str | None) -> Callable[[dict[str, Any]], str]:
    text_columns = [column.key for column in columns if column.attribute not in {"href", "src"}]

    def describe(row: dict[str, Any]) -> str:
        for key in [*text_columns, key_field]:
            if key and row.get(key):
                return _short(row[key])
        return "(row)"

    return describe


def _short(value: Any, limit: int = 80) -> str:
    text = " | ".join(value) if isinstance(value, list) else str(value or "")
    return text if len(text) <= limit else f"{text[: limit - 1]}..."


def _link(settings: Settings, path: str) -> str:
    return f"{settings.public_url.rstrip('/')}{path}"


# Reading runs -----------------------------------------------------------------------


async def list_runs(
    session: AsyncSession, monitor_id: str, *, limit: int = 20, cursor: str | None = None
) -> tuple[list[MonitorRun], str | None]:
    stmt = (
        select(MonitorRun)
        .where(MonitorRun.monitor_id == monitor_id)
        .order_by(MonitorRun.started_at.desc(), MonitorRun.id.desc())
        .limit(limit + 1)
        .execution_options(populate_existing=True)
    )
    if cursor:
        started_at, run_id = _decode_cursor(cursor)
        stmt = stmt.where(
            (MonitorRun.started_at < started_at)
            | ((MonitorRun.started_at == started_at) & (MonitorRun.id < run_id))
        )
    rows = list((await session.scalars(stmt)).all())
    page = rows[:limit]
    next_cursor = _encode_cursor(page[-1]) if len(rows) > limit else None
    return page, next_cursor


def _encode_cursor(run: MonitorRun) -> str:
    return base64.urlsafe_b64encode(f"{run.started_at.isoformat()}|{run.id}".encode()).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        started_at, run_id = raw.split("|", 1)
        return datetime.fromisoformat(started_at), run_id
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise InvalidCursorError("The cursor is invalid.") from exc


def run_to_response(run: MonitorRun) -> MonitorRunResponse:
    summary_data = run.summary or None
    diff_response: RunDiffResponse | None = None
    if run.diff:
        columns = [DatasetColumn.model_validate(column) for column in run.diff.get("columns", [])]
        labels = {column.key: column.label for column in columns}
        diff_response = RunDiffResponse(
            dataset_label=run.diff.get("dataset_label", ""),
            key_field=run.diff.get("key_field"),
            columns=columns,
            added=run.diff.get("added", []),
            removed=run.diff.get("removed", []),
            changed=[
                ChangedRowResponse(
                    key=change["key"],
                    row=change["row"],
                    fields=[
                        FieldChangeResponse(
                            field=item["field"],
                            label=labels.get(item["field"], item["field"]),
                            before=item["before"],
                            after=item["after"],
                        )
                        for item in change["fields"]
                    ],
                )
                for change in run.diff.get("changed", [])
            ],
        )
    return MonitorRunResponse(
        id=run.id,
        monitor_id=run.monitor_id,
        job_id=run.job_id,
        result_id=run.result_id,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        summary=RunSummary(
            **{key: summary_data.get(key, 0) for key in ("added", "removed", "changed", "total")}
        )
        if summary_data
        else None,
        diff=diff_response,
        note=summary_data.get("note") if summary_data else None,
        error=run.error,
        notification_status=run.notification_status,
        notification_error=run.notification_error,
    )


def make_test_alert(monitor: Monitor, settings: Settings) -> Alert:
    return Alert(
        event="monitor.test",
        monitor_id=monitor.id,
        monitor_name=monitor.name,
        page_url=monitor.url,
        monitor_link=_link(settings, f"/monitors/{monitor.id}"),
        headline=f"{monitor.name}: test alert from Scrapable",
        preview=["Alerts for this monitor will arrive here."],
    )
