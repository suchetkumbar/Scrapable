"""End-to-end scraper tests against a local fixture site using a real headless browser."""

import pytest

from backend.app.schemas.scrape import ScrapeRequest
from backend.app.services.scraper import (
    PageFetchError,
    ProgressUpdate,
    RobotsBlockedError,
    ScrapeCancelledError,
    ScraperDeps,
    UnsafeTargetError,
    scrape_page,
)

pytestmark = [pytest.mark.browser, pytest.mark.anyio]

FAST = {"render_delay_ms": 0, "timeout_ms": 15000, "enable_infinite_scroll": False}


async def test_single_page_extraction(site_url: str, fixture_deps: ScraperDeps) -> None:
    result = await scrape_page(ScrapeRequest(url=f"{site_url}/list/1.html", **FAST), fixture_deps)

    assert result.title == "Catalog page 1"
    assert result.description.startswith("Fixture catalog listing page 1")
    assert "Item 1-A" in result.headings
    assert result.tables[0].caption == "Prices 1"
    assert result.pagination.pages_scraped == 1
    assert result.pagination.has_pagination is True
    assert result.robots.status == "allowed"


async def test_follows_pagination_up_to_limit(site_url: str, fixture_deps: ScraperDeps) -> None:
    progress: list[int] = []

    async def record(update: ProgressUpdate) -> None:
        progress.append(update.progress)

    request = ScrapeRequest(url=f"{site_url}/list/1.html", pagination_mode="all", page_limit=5, **FAST)
    result = await scrape_page(request, fixture_deps, on_progress=record)

    assert [summary.title for summary in result.pagination.page_summaries] == [
        "Catalog page 1",
        "Catalog page 2",
        "Catalog page 3",
    ]
    assert result.pagination.stopped_reason == "No further pagination targets were detected."
    assert result.title == "Catalog page 1"  # no "(+N pages)" suffix; pagination reports the count
    assert result.pagination.strategy == "multi_page_navigation"
    assert progress == sorted(progress)
    assert progress[-1] == 100


async def test_next_mode_stops_after_two_pages(site_url: str, fixture_deps: ScraperDeps) -> None:
    request = ScrapeRequest(url=f"{site_url}/list/1.html", pagination_mode="next", **FAST)
    result = await scrape_page(request, fixture_deps)
    assert result.pagination.pages_scraped == 2
    assert result.final_url.endswith("/list/2.html")


async def test_content_navigation_is_not_pagination(site_url: str, fixture_deps: ScraperDeps) -> None:
    request = ScrapeRequest(url=f"{site_url}/article.html", pagination_mode="all", page_limit=3, **FAST)
    result = await scrape_page(request, fixture_deps)
    assert result.pagination.pages_scraped == 1
    assert all(candidate.kind != "next" for candidate in result.pagination.candidates)


async def test_robots_disallow_blocks_scrape(site_url: str, fixture_deps: ScraperDeps) -> None:
    with pytest.raises(RobotsBlockedError, match="disallows"):
        await scrape_page(ScrapeRequest(url=f"{site_url}/private/secret.html", **FAST), fixture_deps)


async def test_redirect_to_blocked_host_is_stopped(site_url: str, fixture_deps: ScraperDeps) -> None:
    with pytest.raises(UnsafeTargetError, match="private or internal"):
        await scrape_page(ScrapeRequest(url=f"{site_url}/redirect-to-blocked", **FAST), fixture_deps)


async def test_blocked_target_is_rejected_before_launch(site_url: str, fixture_deps: ScraperDeps) -> None:
    port = site_url.rsplit(":", 1)[1]
    with pytest.raises(UnsafeTargetError):
        await scrape_page(ScrapeRequest(url=f"http://localhost:{port}/list/1.html", **FAST), fixture_deps)


async def test_missing_page_reports_status(site_url: str, fixture_deps: ScraperDeps) -> None:
    with pytest.raises(PageFetchError, match="404"):
        await scrape_page(ScrapeRequest(url=f"{site_url}/missing.html", **FAST), fixture_deps)


async def test_progress_callback_can_cancel(site_url: str, fixture_deps: ScraperDeps) -> None:
    async def cancel(_update: ProgressUpdate) -> None:
        raise ScrapeCancelledError("The scrape was cancelled.")

    with pytest.raises(ScrapeCancelledError):
        await scrape_page(
            ScrapeRequest(url=f"{site_url}/list/1.html", **FAST), fixture_deps, on_progress=cancel
        )


async def test_browser_is_reused_across_scrapes(site_url: str, fixture_deps: ScraperDeps) -> None:
    await scrape_page(ScrapeRequest(url=f"{site_url}/list/1.html", **FAST), fixture_deps)
    first = fixture_deps.browsers._browser
    await scrape_page(ScrapeRequest(url=f"{site_url}/list/2.html", **FAST), fixture_deps)
    assert fixture_deps.browsers._browser is first


async def test_safe_redirects_are_still_followed(site_url: str, fixture_deps: ScraperDeps) -> None:
    result = await scrape_page(ScrapeRequest(url=f"{site_url}/redirect-to-page-2", **FAST), fixture_deps)
    assert result.final_url.endswith("/list/2.html")
    assert result.title == "Catalog page 2"


async def test_page_scripts_cannot_reach_blocked_hosts(site_url: str, fixture_deps: ScraperDeps) -> None:
    from tests.conftest import FixtureHandler

    FixtureHandler.seen_hosts.clear()
    result = await scrape_page(ScrapeRequest(url=f"{site_url}/beacon.html", **FAST), fixture_deps)
    assert result.title == "Beacon page"
    assert not any("internal-beacon" in hit for hit in FixtureHandler.seen_hosts)
