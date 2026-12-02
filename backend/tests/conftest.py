from __future__ import annotations

import asyncio
import os
import shutil
import threading
import uuid
from collections.abc import AsyncIterator, Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.core.config import Settings
from backend.app.db.migrate import upgrade_to_head
from backend.app.services.browser_pool import BrowserPool
from backend.app.services.playwright_runtime import inspect_playwright
from backend.app.services.robots import RobotsChecker
from backend.app.services.scraper import ScraperDeps
from backend.app.services.url_safety import UrlGuard
from backend.app.services.worker import close_scraper_deps

SITE_DIR = Path(__file__).parent / "fixtures" / "site"


class HostBlockingGuard(UrlGuard):
    """Allows the loopback fixture server but blocks an explicit set of hostnames."""

    def __init__(self, blocked_hosts: set[str]) -> None:
        super().__init__(allow_private=True)
        self.blocked_hosts = blocked_hosts

    def _host_problem(self, host: str) -> str | None:
        if host in self.blocked_hosts:
            return "This address points to a private or internal network and cannot be scraped."
        return None


class FixtureHandler(SimpleHTTPRequestHandler):
    # Host headers of every request, so tests can prove blocked hosts were never contacted.
    seen_hosts: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        FixtureHandler.seen_hosts.append(f"{self.headers.get('Host', '')}{self.path}")
        if self.path.startswith("/redirect-to-page-2"):
            self.send_response(302)
            self.send_header("Location", "/list/2.html")
            self.end_headers()
            return
        if self.path.startswith("/redirect-to-blocked"):
            port = self.server.server_address[1]
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{port}/list/1.html")
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture(scope="session")
def site_url() -> Iterator[str]:
    handler = partial(FixtureHandler, directory=str(SITE_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def fixture_deps() -> AsyncIterator[ScraperDeps]:
    guard = HostBlockingGuard(blocked_hosts={"localhost"})
    deps = ScraperDeps(
        browsers=BrowserPool("chromium"),
        user_agent="ScrapableTest/1.0",
        guard=guard,
        robots=RobotsChecker(guard=guard, user_agent="ScrapableTest/1.0", robots_user_agent="ScrapableBot"),
        max_crawl_delay_seconds=0,
    )
    yield deps
    await close_scraper_deps(deps)


# Set SCRAPABLE_TEST_DATABASE_URL=postgresql+asyncpg://user@host:port/postgres to run on Postgres.
POSTGRES_URL = os.environ.get("SCRAPABLE_TEST_DATABASE_URL", "")


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> str:
    """Run every migration once per test session; each test gets a copy of the result."""
    if POSTGRES_URL:
        asyncio.run(
            _pg_admin(["DROP DATABASE IF EXISTS scrapable_template", "CREATE DATABASE scrapable_template"])
        )
        upgrade_to_head(_pg_url("scrapable_template"))
        return "scrapable_template"
    path = tmp_path_factory.mktemp("template") / "template.db"
    upgrade_to_head(f"sqlite+aiosqlite:///{path.as_posix()}")
    return str(path)


@pytest.fixture
def db_url(tmp_path: Path, migrated_template: str) -> Iterator[str]:
    """A fresh database at the latest migration."""
    if POSTGRES_URL:
        name = f"test_{uuid.uuid4().hex[:12]}"
        asyncio.run(_pg_admin([f"CREATE DATABASE {name} TEMPLATE {migrated_template}"]))
        yield _pg_url(name)
        asyncio.run(_pg_admin([f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"]))
        return
    target = tmp_path / "test.db"
    for suffix in ("", "-wal", "-shm"):
        source = Path(f"{migrated_template}{suffix}")
        if source.exists():
            shutil.copyfile(source, Path(f"{target}{suffix}"))
    yield f"sqlite+aiosqlite:///{target.as_posix()}"


def _pg_url(database: str) -> str:
    return str(make_url(POSTGRES_URL).set(database=database).render_as_string(hide_password=False))


async def _pg_admin(statements: list[str]) -> None:
    engine = create_async_engine(POSTGRES_URL, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        for statement in statements:
            await connection.execute(text(statement))
    await engine.dispose()


@pytest.fixture
def settings(db_url: str) -> Settings:
    return Settings(
        database_url=db_url,
        auto_migrate=False,
        run_worker=False,
        database_pool=not POSTGRES_URL,
        max_concurrent_jobs=2,
        job_lease_seconds=30,
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if inspect_playwright("chromium").installed:
        return
    skip = pytest.mark.skip(reason="Playwright Chromium is not installed (run npm run setup:playwright)")
    for item in items:
        if "browser" in item.keywords:
            item.add_marker(skip)
