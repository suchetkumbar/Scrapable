from __future__ import annotations

import shutil
import threading
from collections.abc import AsyncIterator, Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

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


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run every migration once per test session; each test gets a copy of the result."""
    path = tmp_path_factory.mktemp("template") / "template.db"
    upgrade_to_head(f"sqlite+aiosqlite:///{path.as_posix()}")
    return path


@pytest.fixture
def db_url(tmp_path: Path, migrated_template: Path) -> str:
    """A fresh SQLite database at the latest migration."""
    target = tmp_path / "test.db"
    for suffix in ("", "-wal", "-shm"):
        source = Path(f"{migrated_template}{suffix}")
        if source.exists():
            shutil.copyfile(source, Path(f"{target}{suffix}"))
    return f"sqlite+aiosqlite:///{target.as_posix()}"


@pytest.fixture
def settings(db_url: str) -> Settings:
    return Settings(
        database_url=db_url,
        auto_migrate=False,
        run_worker=False,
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
