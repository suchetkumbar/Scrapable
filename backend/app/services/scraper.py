"""Browser orchestration: render pages, follow pagination and hand raw output to `extraction`."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, Route
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from backend.app.schemas.scrape import PaginationCandidate, PaginationMode, ScrapeRequest, ScrapeResponse
from backend.app.services.browser_pool import BrowserPool
from backend.app.services.dataset_script import DATASET_SCRIPT
from backend.app.services.egress_proxy import BLOCKED_HEADER, EgressProxy
from backend.app.services.errors import (
    BlockedAccessError,
    PageFetchError,
    PlaywrightUnavailableError,
    RobotsBlockedError,
    ScrapeCancelledError,
    ScraperError,
    ScrapeTimeoutError,
    UnsafeTargetError,
)
from backend.app.services.extraction import (
    PageSnapshot,
    build_response,
    merge_pagination_candidates,
    normalize_url,
    select_next_candidate,
    snapshot_from_raw,
)
from backend.app.services.extraction_script import EXTRACTION_SCRIPT
from backend.app.services.robots import RobotsChecker, RobotsCheckResult
from backend.app.services.url_safety import UnsafeUrlError, UrlGuard

__all__ = [
    "BlockedAccessError",
    "PageFetchError",
    "PlaywrightUnavailableError",
    "ProgressUpdate",
    "RobotsBlockedError",
    "ScrapeCancelledError",
    "ScrapeTimeoutError",
    "ScraperDeps",
    "ScraperError",
    "UnsafeTargetError",
    "requested_page_target",
    "scrape_page",
]

logger = logging.getLogger(__name__)

# Extraction reads these from the DOM, so their bytes never need to be downloaded.
SKIPPED_RESOURCE_TYPES = frozenset({"image", "media", "font"})

LOAD_MORE_SCRIPT = """
() => {
  const terms = ["load more", "show more", "see more", "view more", "more results"];
  for (const element of Array.from(document.querySelectorAll("button, a"))) {
    const label = (element.innerText || element.textContent || element.getAttribute("aria-label") || "")
      .replace(/\\s+/g, " ")
      .trim()
      .toLowerCase();
    if (!label) continue;

    const style = window.getComputedStyle(element);
    const visible = style.display !== "none" && style.visibility !== "hidden";
    const disabled = element.matches(":disabled") || element.getAttribute("aria-disabled") === "true";
    if (!visible || disabled) continue;

    if (terms.some((term) => label.includes(term))) {
      element.click();
      return true;
    }
  }
  return false;
}
"""
SCROLL_HEIGHT_SCRIPT = (
    "() => Math.max(document.body.scrollHeight || 0, document.documentElement.scrollHeight || 0)"
)


@dataclass(frozen=True)
class ProgressUpdate:
    stage: str
    progress: int
    pages_completed: int
    pages_target: int


ProgressCallback = Callable[[ProgressUpdate], Awaitable[None]]


@dataclass
class ScraperDeps:
    """Collaborators the scraper needs; injected so tests can swap them out."""

    browsers: BrowserPool
    user_agent: str
    guard: UrlGuard
    robots: RobotsChecker
    max_crawl_delay_seconds: float = 10.0
    egress: EgressProxy | None = None


@dataclass
class _NetworkGuardState:
    blocked_navigation_urls: list[str] = field(default_factory=list)


def requested_page_target(pagination_mode: PaginationMode, page_limit: int) -> int:
    if pagination_mode == "current":
        return 1
    if pagination_mode == "next":
        return 2
    return max(page_limit, 1)


@dataclass
class _Run:
    """Mutable state for one scrape."""

    request: ScrapeRequest
    deps: ScraperDeps
    on_progress: ProgressCallback | None
    pages_requested: int
    guard_state: _NetworkGuardState = field(default_factory=_NetworkGuardState)

    async def report(self, stage: str, progress: int, pages_completed: int) -> None:
        if self.on_progress is not None:
            await self.on_progress(
                ProgressUpdate(stage, max(0, min(progress, 100)), pages_completed, self.pages_requested)
            )


async def scrape_page(
    request: ScrapeRequest,
    deps: ScraperDeps,
    *,
    on_progress: ProgressCallback | None = None,
) -> ScrapeResponse:
    """Scrape ``request.url`` and, depending on the pagination mode, the pages after it.

    Cancellation is cooperative through asyncio: cancelling the task stops the scrape at the next
    await. ``on_progress`` may also raise ``ScrapeCancelledError`` to stop it.
    """
    target_url = normalize_url(str(request.url))
    await _ensure_safe(deps.guard, target_url)

    run = _Run(
        request=request,
        deps=deps,
        on_progress=on_progress,
        pages_requested=requested_page_target(request.pagination_mode, request.page_limit),
    )
    await run.report("Preparing scrape...", 4, 0)

    snapshots: list[PageSnapshot] = []
    candidates: list[PaginationCandidate] = []
    visited_urls: list[str] = []
    visited_lookup: set[str] = set()
    next_url: str | None = target_url
    has_pagination = False
    supports_infinite_scroll = False
    strategy = "single_page"
    stopped_reason: str | None = None
    first_robots: RobotsCheckResult | None = None

    await run.report("Opening browser...", 10, 0)
    try:
        async with deps.browsers.context(
            viewport={"width": 1440, "height": 960},
            user_agent=deps.user_agent,
            service_workers="block",
            accept_downloads=False,
        ) as context:
            await context.route("**/*", lambda route: _guard_route(route, run))
            page = await context.new_page()
            page.set_default_timeout(request.timeout_ms)
            page.set_default_navigation_timeout(request.timeout_ms)

            for page_number in range(1, run.pages_requested + 1):
                current_url = normalize_url(next_url or target_url)
                if current_url in visited_lookup:
                    stopped_reason = "Detected a pagination loop, so the scrape stopped safely."
                    break

                if page_number > 1 and first_robots and first_robots.crawl_delay:
                    delay = min(first_robots.crawl_delay, deps.max_crawl_delay_seconds)
                    await run.report(
                        f"Honouring robots.txt crawl delay ({delay:g}s)...",
                        _page_progress(page_number, run.pages_requested, 0.02),
                        page_number - 1,
                    )
                    await asyncio.sleep(delay)

                try:
                    snapshot = await _capture_snapshot(run, page, current_url, page_number)
                except (
                    RobotsBlockedError,
                    BlockedAccessError,
                    PageFetchError,
                    ScrapeTimeoutError,
                    UnsafeTargetError,
                ) as exc:
                    if page_number == 1:
                        raise
                    stopped_reason = str(exc)
                    break

                first_robots = first_robots or snapshot.robots
                snapshots.append(snapshot)
                visited_urls.append(snapshot.final_url)
                visited_lookup.update({snapshot.final_url, snapshot.url})
                has_pagination = has_pagination or snapshot.has_pagination
                supports_infinite_scroll = supports_infinite_scroll or snapshot.supports_infinite_scroll
                candidates = merge_pagination_candidates(candidates, snapshot.pagination_candidates)

                await run.report(
                    f"Captured page {len(snapshots)} of up to {run.pages_requested}.",
                    _page_progress(page_number, run.pages_requested, 0.9),
                    len(snapshots),
                )

                if request.pagination_mode == "current" or page_number >= run.pages_requested:
                    break

                candidate = select_next_candidate(snapshot.pagination_candidates, visited_lookup)
                if candidate is None or not candidate.href:
                    if snapshot.supports_infinite_scroll:
                        strategy = "infinite_scroll"
                        stopped_reason = "Loaded all available content on the current scrolling surface."
                    else:
                        stopped_reason = "No further pagination targets were detected."
                    break

                next_url = candidate.href
                strategy = "multi_page_navigation" if request.pagination_mode == "all" else "next_navigation"
    except ScraperError:
        raise
    except PlaywrightError as exc:
        raise PlaywrightUnavailableError("The scraping browser stopped unexpectedly. Please retry.") from exc

    if not snapshots:
        raise ScrapeTimeoutError("No page content was captured during the scrape.")

    await run.report("Aggregating results...", 94, len(snapshots))
    response = build_response(
        page_snapshots=snapshots,
        request=request,
        has_pagination=has_pagination,
        supports_infinite_scroll=supports_infinite_scroll,
        strategy=strategy,
        stopped_reason=stopped_reason,
        candidates=candidates,
        visited_urls=visited_urls,
        pages_requested=run.pages_requested,
        robots=first_robots or snapshots[0].robots,
    )
    await run.report("Scrape complete.", 100, response.pagination.pages_scraped)
    return response


async def _ensure_safe(guard: UrlGuard, url: str) -> None:
    try:
        await guard.validate_async(url)
    except UnsafeUrlError as exc:
        raise UnsafeTargetError(str(exc)) from exc


async def _guard_route(route: Route, run: _Run) -> None:
    """Gate every browser request through the URL guard, including each redirect hop.

    Chromium follows redirects internally without re-invoking route handlers, so requests are
    fetched here with redirects disabled and each Location header is validated before the
    response is handed back to the browser (which then requests the next hop).
    """
    request = route.request
    is_navigation = request.is_navigation_request()

    async def block(url: str) -> None:
        if is_navigation:
            run.guard_state.blocked_navigation_urls.append(url)
        await route.abort("blockedbyclient")

    try:
        if not await run.deps.guard.is_allowed_async(request.url):
            await block(request.url)
            return
        if request.resource_type in SKIPPED_RESOURCE_TYPES:
            await route.abort("blockedbyclient")
            return

        try:
            response = await route.fetch(max_redirects=0, timeout=run.request.timeout_ms)
        except PlaywrightError:
            # An HTTPS tunnel the egress proxy refused surfaces here as a connection error.
            host = urlsplit(request.url).hostname or ""
            if run.deps.egress is not None and run.deps.egress.was_blocked(host):
                await block(request.url)
            else:
                await route.abort("failed")
            return
        if response.headers.get(BLOCKED_HEADER) == "blocked":
            await block(request.url)
            return

        location = response.headers.get("location")
        if 300 <= response.status < 400 and location:
            next_hop = urljoin(request.url, location)
            if not await run.deps.guard.is_allowed_async(next_hop):
                await block(next_hop)
                return
        await route.fulfill(response=response)
    except PlaywrightError:
        # The page or context closed while this request was in flight.
        return


async def _capture_snapshot(run: _Run, page: Page, url: str, page_number: int) -> PageSnapshot:
    request, deps, total = run.request, run.deps, run.pages_requested
    await _ensure_safe(deps.guard, url)

    await run.report(
        f"Checking robots.txt for page {page_number}...",
        _page_progress(page_number, total, 0.1),
        page_number - 1,
    )
    robots = await deps.robots.check(url)
    if robots.status.startswith("unreachable_unsafe"):
        raise UnsafeTargetError("The site led to a private or internal address, so the scrape was stopped.")
    if not robots.allowed:
        reason = (
            "robots.txt could not be fetched, so the site is treated as off-limits"
            if robots.status.startswith("unreachable")
            else "robots.txt disallows scraping this page"
        )
        raise RobotsBlockedError(message=f"{reason}: {url}", robots=robots)

    await run.report(
        f"Rendering page {page_number}...", _page_progress(page_number, total, 0.28), page_number - 1
    )
    run.guard_state.blocked_navigation_urls.clear()
    try:
        response = await page.goto(url, wait_until="domcontentloaded")
        await _wait_for_page(page, request)
    except PlaywrightTimeoutError as exc:
        raise ScrapeTimeoutError(f"Timed out while loading {url}.") from exc
    except PlaywrightError as exc:
        if run.guard_state.blocked_navigation_urls:
            raise UnsafeTargetError(
                "The page led to a private or internal address, so the scrape was stopped."
            ) from exc
        raise PageFetchError(message=f"The page could not be loaded: {url}", status_code=502) from exc

    status_code = response.status if response else None
    if status_code in {401, 403, 429}:
        raise BlockedAccessError(
            message=f"Access was blocked by the target website (HTTP {status_code}).",
            status_code=status_code,
        )
    if status_code and status_code >= 400:
        raise PageFetchError(
            message=f"Target page responded with status {status_code}.", status_code=status_code
        )

    if request.enable_infinite_scroll:
        await run.report(
            f"Handling infinite scroll on page {page_number}...",
            _page_progress(page_number, total, 0.46),
            page_number - 1,
        )
        await _expand_infinite_scroll(page, request)

    await run.report(
        f"Extracting page {page_number}...", _page_progress(page_number, total, 0.72), page_number - 1
    )
    raw = await page.evaluate(EXTRACTION_SCRIPT)
    datasets_raw = await _evaluate_datasets(page, request)
    return snapshot_from_raw(
        raw=raw,
        request=request,
        url=url,
        final_url=page.url,
        page_number=page_number,
        status_code=status_code,
        robots=robots,
        datasets_raw=datasets_raw,
    )


async def _evaluate_datasets(page: Page, request: ScrapeRequest) -> object:
    """Run recipe, list detection and JSON-LD collection. A failure here never fails the page."""
    if not request.detect_lists and request.recipe is None:
        argument: dict[str, object] = {"recipe": None, "detect": False, "maxRows": request.max_items}
    else:
        argument = {
            "recipe": request.recipe.model_dump(by_alias=True) if request.recipe else None,
            "detect": request.detect_lists,
            "maxRows": request.max_items,
        }
    try:
        return await page.evaluate(DATASET_SCRIPT, argument)
    except PlaywrightError:
        logger.warning("Structured extraction failed on %s", page.url, exc_info=True)
        return None


async def _wait_for_page(page: Page, request: ScrapeRequest) -> None:
    with contextlib.suppress(PlaywrightTimeoutError):
        await page.wait_for_load_state("networkidle", timeout=min(request.timeout_ms, 10000))
    if request.render_delay_ms:
        await page.wait_for_timeout(request.render_delay_ms)


async def _expand_infinite_scroll(page: Page, request: ScrapeRequest) -> None:
    max_rounds = min(max(request.page_limit * 2, 4), 10)
    stable_rounds = 0
    previous_height = 0

    for _ in range(max_rounds):
        clicked_more = bool(await page.evaluate(LOAD_MORE_SCRIPT))
        current_height = int(await page.evaluate(SCROLL_HEIGHT_SCRIPT))
        await page.evaluate("() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'auto' })")
        await page.wait_for_timeout(max(350, min(request.render_delay_ms, 1200)))
        new_height = int(await page.evaluate(SCROLL_HEIGHT_SCRIPT))

        if new_height <= previous_height and not clicked_more:
            stable_rounds += 1
        else:
            stable_rounds = 0

        previous_height = max(current_height, new_height)
        if stable_rounds >= 2:
            break


def _page_progress(page_number: int, pages_requested: int, page_fraction: float) -> int:
    total_pages = max(pages_requested, 1)
    base = 10 + ((page_number - 1) / total_pages) * 78
    current = base + (78 / total_pages) * max(0.0, min(page_fraction, 1.0))
    return int(min(current, 96))
