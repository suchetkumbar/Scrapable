"""In-memory scrape job orchestration with bounded concurrency and cancellation.

Jobs run on a fixed-size worker pool so a burst of requests queues up instead of
launching an unbounded number of browsers. Persistence arrives in Milestone 2.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from backend.app.schemas.scrape import (
    JobState,
    PaginationMode,
    ScrapeJobStatusResponse,
    ScrapeRequest,
    ScrapeResponse,
)
from backend.app.services.scraper import (
    ScrapeCancelledError,
    ScraperDeps,
    ScraperError,
    requested_page_target,
    scrape_page,
)

logger = logging.getLogger(__name__)

TERMINAL_STATES: frozenset[str] = frozenset({"completed", "failed", "cancelled"})

ScrapeFn = Callable[..., ScrapeResponse]


class JobCapacityError(Exception):
    """Raised when the server or a single client has too many jobs in flight."""


class JobNotFoundError(KeyError):
    pass


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class InternalScrapeJob:
    job_id: str
    client_id: str
    mode: PaginationMode
    pages_target: int
    state: JobState = "queued"
    progress: int = 0
    stage: str = "Waiting for a free scraping slot..."
    pages_completed: int = 0
    error: str | None = None
    result: ScrapeResponse | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    future: Future[None] | None = None
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)


class ScrapeJobManager:
    def __init__(
        self,
        *,
        deps_factory: Callable[[], ScraperDeps],
        max_concurrent_jobs: int = 2,
        max_pending_jobs: int = 20,
        max_active_jobs_per_client: int = 2,
        retention_seconds: int = 3600,
        scrape_fn: ScrapeFn = scrape_page,
    ) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, InternalScrapeJob] = {}
        self._deps_factory = deps_factory
        self._scrape_fn = scrape_fn
        self.max_concurrent_jobs = max_concurrent_jobs
        self._max_pending = max_pending_jobs
        self._max_per_client = max_active_jobs_per_client
        self._retention = timedelta(seconds=retention_seconds)
        self._executor = ThreadPoolExecutor(
            max_workers=max_concurrent_jobs,
            thread_name_prefix="scrape-worker",
        )

    # Public API -----------------------------------------------------------------

    def create_job(self, request: ScrapeRequest, client_id: str) -> ScrapeJobStatusResponse:
        with self._lock:
            self._prune_locked()
            active = [job for job in self._jobs.values() if job.state not in TERMINAL_STATES]
            if len(active) >= self._max_pending:
                raise JobCapacityError("The scraper is at capacity. Please try again in a minute.")
            if sum(1 for job in active if job.client_id == client_id) >= self._max_per_client:
                raise JobCapacityError(
                    "You already have the maximum number of scrapes running. "
                    "Wait for one to finish or cancel it."
                )

            job = InternalScrapeJob(
                job_id=str(uuid4()),
                client_id=client_id,
                mode=request.pagination_mode,
                pages_target=requested_page_target(request.pagination_mode, request.page_limit),
            )
            self._jobs[job.job_id] = job
            job.future = self._executor.submit(self._run_job, job.job_id, request)
            return self._snapshot(job)

    def get_job(self, job_id: str) -> ScrapeJobStatusResponse:
        with self._lock:
            return self._snapshot(self._require(job_id))

    def cancel_job(self, job_id: str) -> ScrapeJobStatusResponse:
        with self._lock:
            job = self._require(job_id)
            if job.state in TERMINAL_STATES:
                return self._snapshot(job)

            job.cancel_event.set()
            if job.state == "queued" and job.future is not None and job.future.cancel():
                self._set_locked(job, state="cancelled", stage="Scrape cancelled.", progress=100)
            else:
                self._set_locked(job, stage="Cancelling scrape...")
            return self._snapshot(job)

    def stats(self) -> dict[str, int]:
        with self._lock:
            running = sum(1 for job in self._jobs.values() if job.state == "running")
            queued = sum(1 for job in self._jobs.values() if job.state == "queued")
        return {"running": running, "queued": queued}

    def shutdown(self) -> None:
        with self._lock:
            for job in self._jobs.values():
                job.cancel_event.set()
        self._executor.shutdown(wait=False, cancel_futures=True)

    # Worker ---------------------------------------------------------------------

    def _run_job(self, job_id: str, request: ScrapeRequest) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.cancel_event.is_set():
                if job is not None:
                    self._set_locked(job, state="cancelled", stage="Scrape cancelled.", progress=100)
                return
            self._set_locked(job, state="running", progress=3, stage="Starting scrape...")
            cancel_event = job.cancel_event

        def on_progress(stage: str, progress: int, pages_completed: int, pages_target: int) -> None:
            self._update(
                job_id,
                progress=progress,
                stage=stage,
                pages_completed=pages_completed,
                pages_target=pages_target,
            )

        try:
            result = self._scrape_fn(
                request,
                self._deps_factory(),
                progress_callback=on_progress,
                cancel_event=cancel_event,
            )
        except ScrapeCancelledError:
            self._update(job_id, state="cancelled", progress=100, stage="Scrape cancelled.")
        except ScraperError as exc:
            self._update(job_id, state="failed", progress=100, stage="Scrape failed.", error=str(exc))
        except Exception:
            logger.exception("Unexpected failure in scrape job %s for %s", job_id, request.url)
            self._update(
                job_id,
                state="failed",
                progress=100,
                stage="Scrape failed.",
                error=f"An unexpected error occurred while scraping (reference {job_id[:8]}).",
            )
        else:
            self._update(
                job_id,
                state="completed",
                progress=100,
                stage="Scrape complete.",
                pages_completed=result.pagination.pages_scraped,
                pages_target=max(result.pagination.pages_requested, 1),
                result=result,
            )

    # Internals ------------------------------------------------------------------

    def _require(self, job_id: str) -> InternalScrapeJob:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        return job

    def _update(self, job_id: str, **changes: Any) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                self._set_locked(job, **changes)

    @staticmethod
    def _set_locked(job: InternalScrapeJob, **changes: Any) -> None:
        if job.state in TERMINAL_STATES and "state" not in changes:
            return
        for key, value in changes.items():
            setattr(job, key, value)
        job.updated_at = _utcnow()

    def _prune_locked(self) -> None:
        cutoff = _utcnow() - self._retention
        expired = [
            job_id
            for job_id, job in self._jobs.items()
            if job.state in TERMINAL_STATES and job.updated_at < cutoff
        ]
        for job_id in expired:
            del self._jobs[job_id]

    @staticmethod
    def _snapshot(job: InternalScrapeJob) -> ScrapeJobStatusResponse:
        return ScrapeJobStatusResponse(
            job_id=job.job_id,
            state=job.state,
            progress=job.progress,
            stage=job.stage,
            mode=job.mode,
            pages_completed=job.pages_completed,
            pages_target=max(job.pages_target, 1),
            error=job.error,
            result=job.result,
            created_at=job.created_at,
            updated_at=job.updated_at,
        )
