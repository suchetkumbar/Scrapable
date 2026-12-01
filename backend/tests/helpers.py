"""Shared helpers for tests that drive the worker and API with fake scrapes."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from backend.app.db.database import Database
from backend.app.repositories import jobs as job_repo
from backend.app.schemas.scrape import ScrapeJobStatusResponse, ScrapeRequest, ScrapeResponse
from backend.app.services.scraper import ProgressUpdate
from tests.factories import make_response


async def instant_scrape(request: ScrapeRequest, _deps: Any, *, on_progress: Any = None) -> ScrapeResponse:
    if on_progress is not None:
        await on_progress(ProgressUpdate("Rendering page 1...", 40, 0, 1))
    return make_response(str(request.url))


def blocking_scrape(release: asyncio.Event | None = None) -> Callable[..., Any]:
    """A scrape that reports progress and then waits until ``release`` is set (or forever)."""

    async def scrape(request: ScrapeRequest, _deps: Any, *, on_progress: Any = None) -> ScrapeResponse:
        await on_progress(ProgressUpdate("Rendering page 1...", 40, 0, 1))
        while release is None or not release.is_set():
            await asyncio.sleep(0.02)
            await on_progress(ProgressUpdate("Rendering page 1...", 41, 0, 1))
        return make_response(str(request.url))

    return scrape


def wait_for_state(
    db_url: str, job_id: str, states: set[str], timeout: float = 10.0
) -> ScrapeJobStatusResponse:
    """Poll the database from synchronous test code until a job reaches one of ``states``."""

    async def read() -> ScrapeJobStatusResponse | None:
        db = Database(db_url)
        try:
            async with db.session() as session:
                return await job_repo.get_status(session, job_id)
        finally:
            await db.dispose()

    deadline = time.monotonic() + timeout
    status = None
    while time.monotonic() < deadline:
        status = asyncio.run(read())
        if status is not None and status.state in states:
            return status
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} stayed {status.state if status else 'missing'}")


class AuthedClient(TestClient):
    """A TestClient that signs up a user on entry, like a browser with a session cookie."""

    user_id: str
    email: str = "tester@example.com"
    password: str = "correct horse battery staple"

    def __enter__(self) -> AuthedClient:
        super().__enter__()
        credentials = {"email": self.email, "password": self.password}
        response = self.post("/api/auth/register", json=credentials)
        if response.status_code == 409:  # Same database as an earlier client: sign in instead.
            response = self.post("/api/auth/login", json=credentials)
        assert response.status_code in {200, 201}, response.text
        self.user_id = response.json()["user"]["id"]
        self.headers["X-Requested-With"] = "scrapable"
        return self
