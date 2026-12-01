import asyncio
import threading

import pytest

from backend.app.core.config import Settings
from backend.app.db.database import Database
from backend.app.repositories import jobs as job_repo
from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.errors import PageFetchError
from backend.app.services.worker import ScrapeWorker
from tests.helpers import blocking_scrape, instant_scrape, wait_for_state


def enqueue(db_url: str, url: str = "https://example.com/") -> str:
    async def create() -> str:
        db = Database(db_url)
        try:
            async with db.session() as session:
                job = await job_repo.create_job(
                    session, request=ScrapeRequest(url=url), client_id="c", pages_target=1
                )
                return job.id
        finally:
            await db.dispose()

    return asyncio.run(create())


def cancel(db_url: str, job_id: str) -> None:
    async def run() -> None:
        db = Database(db_url)
        async with db.session() as session:
            await job_repo.request_cancel(session, job_id)
        await db.dispose()

    asyncio.run(run())


@pytest.fixture
def start_worker(settings: Settings):
    workers: list[ScrapeWorker] = []

    def start(scrape_fn, **overrides) -> ScrapeWorker:
        worker = ScrapeWorker(
            settings.model_copy(update=overrides),
            scrape_fn=scrape_fn,
            deps_factory=lambda: None,  # type: ignore[arg-type,return-value]
        )
        worker.start()
        workers.append(worker)
        return worker

    yield start
    for worker in workers:
        worker.stop()


def test_job_completes_and_result_is_stored(settings: Settings, start_worker) -> None:
    changes: list[str] = []
    worker = start_worker(instant_scrape)
    worker._on_change = changes.append
    job_id = enqueue(settings.database_url)
    worker.wake()

    status = wait_for_state(settings.database_url, job_id, {"completed"})
    assert status.result_id is not None
    assert status.progress == 100
    assert job_id in changes


def test_errors_are_sanitised(settings: Settings, start_worker) -> None:
    async def known(*_args, **_kwargs):
        raise PageFetchError(message="Target page responded with status 404.", status_code=404)

    async def unknown(*_args, **_kwargs):
        raise RuntimeError("secret internal path C:/server/thing")

    worker = start_worker(known)
    job_id = enqueue(settings.database_url)
    failed = wait_for_state(settings.database_url, job_id, {"failed"})
    assert failed.error == "Target page responded with status 404."
    worker.stop()

    start_worker(unknown)
    job_id = enqueue(settings.database_url)
    error = wait_for_state(settings.database_url, job_id, {"failed"}).error or ""
    assert "secret" not in error
    assert job_id[:8] in error


def test_running_job_is_cancelled_immediately(settings: Settings, start_worker) -> None:
    worker = start_worker(blocking_scrape())
    job_id = enqueue(settings.database_url)
    worker.wake()
    wait_for_state(settings.database_url, job_id, {"running"})

    cancel(settings.database_url, job_id)
    worker.cancel(job_id)
    assert (
        wait_for_state(settings.database_url, job_id, {"cancelled"}, timeout=5).stage == "Scrape cancelled."
    )


def test_cancel_flag_alone_stops_a_job_in_another_process(settings: Settings, start_worker) -> None:
    start_worker(blocking_scrape())
    job_id = enqueue(settings.database_url)
    wait_for_state(settings.database_url, job_id, {"running"})

    cancel(settings.database_url, job_id)  # no worker.cancel(): only the database flag is set
    wait_for_state(settings.database_url, job_id, {"cancelled"}, timeout=5)


def test_concurrency_is_bounded(settings: Settings, start_worker) -> None:
    release = threading.Event()

    async def scrape(request, deps, *, on_progress):
        while not release.is_set():
            await asyncio.sleep(0.02)
        return await instant_scrape(request, deps, on_progress=on_progress)

    start_worker(scrape, max_concurrent_jobs=1)
    first, second = enqueue(settings.database_url), enqueue(settings.database_url)
    wait_for_state(settings.database_url, first, {"running"})
    assert wait_for_state(settings.database_url, second, {"queued"}).state == "queued"
    release.set()
    wait_for_state(settings.database_url, second, {"completed"})


def test_shutdown_releases_running_jobs_for_the_next_worker(settings: Settings, start_worker) -> None:
    worker = start_worker(blocking_scrape())
    job_id = enqueue(settings.database_url)
    wait_for_state(settings.database_url, job_id, {"running"})

    worker.stop()
    assert wait_for_state(settings.database_url, job_id, {"queued"}).stage == "Resuming after a restart..."

    start_worker(instant_scrape)
    wait_for_state(settings.database_url, job_id, {"completed"})
