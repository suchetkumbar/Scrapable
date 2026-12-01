"""Database access for scrape jobs and results.

The jobs table is also the work queue. Claiming uses a conditional UPDATE, so any number of
worker processes can compete for jobs without double-processing, and leases let jobs owned by a
crashed worker be picked up again.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.base import utcnow
from backend.app.db.models import ScrapeJob, ScrapeResult
from backend.app.schemas.scrape import ScrapeJobStatusResponse, ScrapeRequest, ScrapeResponse

ACTIVE_STATES = ("queued", "running")
TERMINAL_STATES = frozenset({"completed", "failed", "cancelled"})


async def create_job(
    session: AsyncSession,
    *,
    request: ScrapeRequest,
    client_id: str,
    pages_target: int,
    owner_id: str | None = None,
) -> ScrapeJob:
    job = ScrapeJob(
        owner_id=owner_id,
        client_id=client_id,
        url=str(request.url),
        options=request.model_dump(mode="json", by_alias=False),
        pages_target=pages_target,
    )
    session.add(job)
    await session.commit()
    return job


async def count_active(session: AsyncSession, *, owner_id: str | None = None) -> int:
    """Queued and running jobs, for one owner or (without owner_id) across the server."""
    stmt = select(func.count()).select_from(ScrapeJob).where(ScrapeJob.state.in_(ACTIVE_STATES))
    if owner_id is not None:
        stmt = stmt.where(ScrapeJob.owner_id == owner_id, ScrapeJob.client_id.not_like("monitor:%"))
    return int(await session.scalar(stmt) or 0)


async def count_by_state(session: AsyncSession) -> dict[str, int]:
    rows = await session.execute(
        select(ScrapeJob.state, func.count())
        .where(ScrapeJob.state.in_(ACTIVE_STATES))
        .group_by(ScrapeJob.state)
    )
    return {state: int(count) for state, count in rows.all()}


async def get_job(session: AsyncSession, job_id: str) -> ScrapeJob | None:
    # populate_existing: progress is written by another engine, so never trust the identity map.
    return await session.scalar(
        select(ScrapeJob).where(ScrapeJob.id == job_id).execution_options(populate_existing=True)
    )


async def get_owned_job(session: AsyncSession, job_id: str, owner_id: str) -> ScrapeJob | None:
    job = await get_job(session, job_id)
    return job if job is not None and job.owner_id == owner_id else None


async def list_active(session: AsyncSession, *, owner_id: str, limit: int = 20) -> list[ScrapeJob]:
    return list(
        (
            await session.scalars(
                select(ScrapeJob)
                .where(ScrapeJob.state.in_(ACTIVE_STATES), ScrapeJob.owner_id == owner_id)
                .order_by(ScrapeJob.created_at.desc())
                .limit(limit)
                .execution_options(populate_existing=True)
            )
        ).all()
    )


async def get_result(
    session: AsyncSession, result_id: str, *, owner_id: str | None = None
) -> ScrapeResult | None:
    result = await session.get(ScrapeResult, result_id)
    if result is not None and owner_id is not None and result.owner_id != owner_id:
        return None
    return result


async def claim_next(session: AsyncSession, *, worker_id: str, lease_seconds: int) -> ScrapeJob | None:
    """Atomically move the oldest queued job to running and return it."""
    for _ in range(5):
        candidate = await session.scalar(
            select(ScrapeJob.id)
            .where(ScrapeJob.state == "queued", ScrapeJob.cancel_requested.is_(False))
            .order_by(ScrapeJob.created_at)
            .limit(1)
        )
        if candidate is None:
            return None

        now = utcnow()
        claimed = await session.execute(
            update(ScrapeJob)
            .where(ScrapeJob.id == candidate, ScrapeJob.state == "queued")
            .values(
                state="running",
                worker_id=worker_id,
                attempts=ScrapeJob.attempts + 1,
                started_at=now,
                lease_expires_at=now + timedelta(seconds=lease_seconds),
                progress=3,
                stage="Starting scrape...",
                error=None,
            )
        )
        await session.commit()
        if _rowcount(claimed) == 1:
            return await get_job(session, candidate)
        # Another worker won the race; try the next job.
    return None


async def record_progress(
    session: AsyncSession,
    job_id: str,
    *,
    worker_id: str,
    lease_seconds: int,
    **fields: Any,
) -> bool:
    """Write progress and extend the lease. Returns True when a cancellation was requested."""
    await session.execute(
        update(ScrapeJob)
        .where(ScrapeJob.id == job_id, ScrapeJob.state == "running", ScrapeJob.worker_id == worker_id)
        .values(lease_expires_at=utcnow() + timedelta(seconds=lease_seconds), **fields)
    )
    await session.commit()
    return bool(await session.scalar(select(ScrapeJob.cancel_requested).where(ScrapeJob.id == job_id)))


async def complete_job(session: AsyncSession, job_id: str, response: ScrapeResponse) -> ScrapeResult:
    job = await session.get(ScrapeJob, job_id)
    if job is None:
        raise LookupError(job_id)

    result = ScrapeResult(
        job_id=job.id,
        owner_id=job.owner_id,
        url=response.url,
        final_url=response.final_url,
        title=response.title,
        description=response.description,
        category_key=response.classification.key,
        category_label=response.classification.label,
        status_code=response.status_code,
        pages_scraped=response.pagination.pages_scraped,
        data=response.model_dump(mode="json", by_alias=False),
        is_preview=bool(job.options.get("preview")),
        monitor_id=job.options.get("monitor_id"),
    )
    session.add(result)
    now = utcnow()
    job.state = "completed"
    job.progress = 100
    job.stage = "Scrape complete."
    job.pages_completed = response.pagination.pages_scraped
    job.pages_target = max(response.pagination.pages_requested, 1)
    job.finished_at = now
    job.lease_expires_at = None
    await session.commit()
    return result


async def finish_job(
    session: AsyncSession, job_id: str, *, state: str, stage: str, error: str | None
) -> None:
    await session.execute(
        update(ScrapeJob)
        .where(ScrapeJob.id == job_id, ScrapeJob.state.in_(ACTIVE_STATES))
        .values(
            state=state, stage=stage, error=error, progress=100, finished_at=utcnow(), lease_expires_at=None
        )
    )
    await session.commit()


async def request_cancel(session: AsyncSession, job_id: str) -> ScrapeJob | None:
    """Cancel a queued job immediately, or flag a running job for its worker to stop."""
    queued = await session.execute(
        update(ScrapeJob)
        .where(ScrapeJob.id == job_id, ScrapeJob.state == "queued")
        .values(
            state="cancelled",
            cancel_requested=True,
            stage="Scrape cancelled.",
            progress=100,
            finished_at=utcnow(),
        )
    )
    if _rowcount(queued) == 0:
        await session.execute(
            update(ScrapeJob)
            .where(ScrapeJob.id == job_id, ScrapeJob.state == "running")
            .values(cancel_requested=True, stage="Cancelling scrape...")
        )
    await session.commit()
    return await get_job(session, job_id)


async def requeue_expired(session: AsyncSession, *, max_attempts: int) -> list[str]:
    """Return jobs whose worker vanished to the queue, or fail them after too many attempts."""
    now = utcnow()
    expired = (
        await session.scalars(
            select(ScrapeJob).where(ScrapeJob.state == "running", ScrapeJob.lease_expires_at < now)
        )
    ).all()

    touched: list[str] = []
    for job in expired:
        touched.append(job.id)
        job.lease_expires_at = None
        job.worker_id = None
        if job.cancel_requested:
            job.state, job.stage, job.progress, job.finished_at = "cancelled", "Scrape cancelled.", 100, now
        elif job.attempts >= max_attempts:
            job.state, job.stage, job.progress, job.finished_at = "failed", "Scrape failed.", 100, now
            job.error = "The scrape was interrupted repeatedly and has been abandoned."
        else:
            job.state, job.stage, job.progress = "queued", "Resuming after an interruption...", 0
    await session.commit()
    return touched


async def delete_old_previews(session: AsyncSession, *, older_than: timedelta) -> int:
    """Remove preview jobs (and their results) once they are no longer needed."""
    cutoff = utcnow() - older_than
    job_ids = list(
        (
            await session.scalars(
                select(ScrapeResult.job_id).where(
                    ScrapeResult.is_preview.is_(True), ScrapeResult.created_at < cutoff
                )
            )
        ).all()
    )
    if job_ids:
        await session.execute(delete(ScrapeResult).where(ScrapeResult.job_id.in_(job_ids)))
        await session.execute(delete(ScrapeJob).where(ScrapeJob.id.in_(job_ids)))
        await session.commit()
    return len(job_ids)


async def release_running(session: AsyncSession, *, worker_id: str) -> None:
    """On graceful shutdown, put this worker's jobs back in the queue for the next start."""
    await session.execute(
        update(ScrapeJob)
        .where(ScrapeJob.state == "running", ScrapeJob.worker_id == worker_id)
        .values(
            state="queued",
            worker_id=None,
            lease_expires_at=None,
            progress=0,
            stage="Resuming after a restart...",
            attempts=ScrapeJob.attempts - 1,
        )
    )
    await session.commit()


async def get_status(
    session: AsyncSession, job_id: str, *, include_result: bool = False
) -> ScrapeJobStatusResponse | None:
    job = await get_job(session, job_id)
    if job is None:
        return None

    result_id: str | None = None
    result: ScrapeResponse | None = None
    if job.state == "completed":
        if include_result:
            stored = await session.scalar(select(ScrapeResult).where(ScrapeResult.job_id == job.id))
            if stored is not None:
                result_id = stored.id
                result = ScrapeResponse.model_validate(stored.data)
        else:
            result_id = await session.scalar(select(ScrapeResult.id).where(ScrapeResult.job_id == job.id))
    return to_status(job, result_id=result_id, result=result)


def to_status(
    job: ScrapeJob, *, result_id: str | None = None, result: ScrapeResponse | None = None
) -> ScrapeJobStatusResponse:
    return ScrapeJobStatusResponse(
        job_id=job.id,
        url=job.url,
        state=job.state,
        progress=job.progress,
        stage=job.stage,
        mode=job.options.get("pagination_mode", "current"),
        pages_completed=job.pages_completed,
        pages_target=max(job.pages_target, 1),
        error=job.error,
        result_id=result_id,
        result=result,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        updated_at=job.updated_at,
    )


def _rowcount(result: Any) -> int:
    return int(getattr(result, "rowcount", 0) or 0)
