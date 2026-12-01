import threading
import time

import pytest

from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.scrape_jobs import JobCapacityError, ScrapeJobManager
from backend.app.services.scraper import PageFetchError, ScrapeCancelledError
from tests.factories import make_response


def wait_for(manager: ScrapeJobManager, job_id: str, states: set[str], timeout: float = 5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = manager.get_job(job_id)
        if job.state in states:
            return job
        time.sleep(0.01)
    raise AssertionError(f"job stayed {manager.get_job(job_id).state}")


def make_manager(scrape_fn, **kwargs) -> ScrapeJobManager:
    return ScrapeJobManager(deps_factory=lambda: None, scrape_fn=scrape_fn, **kwargs)  # type: ignore[arg-type,return-value]


def blocking_scrape(release: threading.Event):
    def scrape(request, deps, progress_callback=None, cancel_event=None):
        progress_callback("Rendering page 1...", 40, 0, 1)
        while not release.is_set():
            if cancel_event.is_set():
                raise ScrapeCancelledError("The scrape was cancelled.")
            time.sleep(0.01)
        return make_response(str(request.url))

    return scrape


REQUEST = ScrapeRequest(url="https://example.com/")


def test_completed_job_reports_result() -> None:
    manager = make_manager(lambda request, deps, **_: make_response())
    job = manager.create_job(REQUEST, "client")
    done = wait_for(manager, job.job_id, {"completed"})
    assert done.progress == 100
    assert done.result is not None
    assert done.result.title == "Example"


def test_progress_is_visible_while_running() -> None:
    release = threading.Event()
    manager = make_manager(blocking_scrape(release))
    job = manager.create_job(REQUEST, "client")
    running = wait_for(manager, job.job_id, {"running"})
    deadline = time.monotonic() + 2
    while manager.get_job(job.job_id).progress != 40 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert manager.get_job(job.job_id).stage == "Rendering page 1..."
    assert running.state == "running"
    release.set()
    wait_for(manager, job.job_id, {"completed"})


def test_running_job_can_be_cancelled() -> None:
    manager = make_manager(blocking_scrape(threading.Event()))
    job = manager.create_job(REQUEST, "client")
    wait_for(manager, job.job_id, {"running"})
    manager.cancel_job(job.job_id)
    assert wait_for(manager, job.job_id, {"cancelled"}).state == "cancelled"


def test_queued_job_is_cancelled_without_running() -> None:
    release = threading.Event()
    calls: list[str] = []

    def scrape(request, deps, progress_callback=None, cancel_event=None):
        calls.append(str(request.url))
        return blocking_scrape(release)(request, deps, progress_callback, cancel_event)

    manager = make_manager(scrape, max_concurrent_jobs=1)
    first = manager.create_job(REQUEST, "a")
    wait_for(manager, first.job_id, {"running"})
    second = manager.create_job(ScrapeRequest(url="https://example.org/"), "b")
    assert second.state == "queued"

    cancelled = manager.cancel_job(second.job_id)
    assert cancelled.state == "cancelled"
    release.set()
    wait_for(manager, first.job_id, {"completed"})
    assert calls == ["https://example.com/"]


def test_per_client_and_global_limits() -> None:
    release = threading.Event()
    manager = make_manager(blocking_scrape(release), max_active_jobs_per_client=1, max_pending_jobs=2)
    manager.create_job(REQUEST, "a")
    with pytest.raises(JobCapacityError, match="maximum number"):
        manager.create_job(REQUEST, "a")
    manager.create_job(REQUEST, "b")
    with pytest.raises(JobCapacityError, match="capacity"):
        manager.create_job(REQUEST, "c")
    release.set()


def test_known_errors_are_shown_and_unknown_errors_are_hidden() -> None:
    def known(request, deps, **_):
        raise PageFetchError(message="Target page responded with status 404.", status_code=404)

    def unknown(request, deps, **_):
        raise RuntimeError("secret internal path C:/server/thing")

    manager = make_manager(known)
    job = wait_for(manager, manager.create_job(REQUEST, "a").job_id, {"failed"})
    assert job.error == "Target page responded with status 404."

    manager = make_manager(unknown)
    job = wait_for(manager, manager.create_job(REQUEST, "a").job_id, {"failed"})
    assert job.error is not None
    assert "secret" not in job.error
    assert job.job_id[:8] in job.error
