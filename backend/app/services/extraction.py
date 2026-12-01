"""Pure functions that turn raw in-page extraction output into API models.

Nothing here touches the browser, so it is cheap to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urldefrag

from backend.app.schemas.datasets import Dataset
from backend.app.schemas.scrape import (
    PaginationCandidate,
    PaginationPageSummary,
    PaginationReport,
    RobotsReport,
    ScrapedImage,
    ScrapedLink,
    ScrapedMeta,
    ScrapedTable,
    ScrapeRequest,
    ScrapeResponse,
)
from backend.app.services.categorizer import classify_scrape
from backend.app.services.datasets import build_page_datasets, merge_datasets
from backend.app.services.robots import RobotsCheckResult


@dataclass
class PageSnapshot:
    page_number: int
    url: str
    final_url: str
    status_code: int | None
    robots: RobotsCheckResult
    title: str
    description: str
    headings: list[str]
    paragraphs: list[str]
    images: list[ScrapedImage]
    links: list[ScrapedLink]
    tables: list[ScrapedTable]
    meta: list[ScrapedMeta]
    raw_result: dict[str, Any]
    pagination_candidates: list[PaginationCandidate]
    next_url: str | None
    has_pagination: bool
    supports_infinite_scroll: bool
    datasets: list[Dataset]


def snapshot_from_raw(
    *,
    raw: Any,
    request: ScrapeRequest,
    url: str,
    final_url: str,
    page_number: int,
    status_code: int | None,
    robots: RobotsCheckResult,
    datasets_raw: Any = None,
) -> PageSnapshot:
    raw_result: dict[str, Any] = raw if isinstance(raw, dict) else {}
    final_url = normalize_url(final_url or url)
    pagination_info = raw_result.get("pagination", {})
    pagination_candidates = normalize_pagination_candidates(pagination_info.get("candidates", []))

    return PageSnapshot(
        page_number=page_number,
        url=url,
        final_url=final_url,
        status_code=status_code,
        robots=robots,
        title=_resolve_title(raw_result, final_url),
        description=_resolve_description(raw_result),
        headings=_dedupe_texts(raw_result.get("headings", []), request.max_items, 2),
        paragraphs=_dedupe_texts(raw_result.get("paragraphs", []), request.max_items, 30),
        images=_normalize_images(raw_result.get("images", []), request.max_items),
        links=_normalize_links(raw_result.get("links", []), request.max_items),
        tables=_normalize_tables(raw_result.get("tables", [])),
        meta=_normalize_meta(raw_result.get("meta", []), robots, status_code),
        raw_result=raw_result,
        pagination_candidates=pagination_candidates,
        next_url=clean_text(pagination_info.get("nextUrl", "")) or None,
        has_pagination=bool(pagination_info.get("hasPagination")) or bool(pagination_candidates),
        supports_infinite_scroll=bool(pagination_info.get("supportsInfiniteScroll")),
        datasets=build_page_datasets(datasets_raw, request.recipe),
    )


def build_response(
    *,
    page_snapshots: list[PageSnapshot],
    request: ScrapeRequest,
    has_pagination: bool,
    supports_infinite_scroll: bool,
    strategy: str,
    stopped_reason: str | None,
    candidates: list[PaginationCandidate],
    visited_urls: list[str],
    pages_requested: int,
    robots: RobotsCheckResult,
) -> ScrapeResponse:
    item_limit = min(request.max_items * max(len(page_snapshots), 1), 400)
    # The first page's own title; the page count is reported separately in `pagination`.
    title = page_snapshots[0].title

    description = page_snapshots[0].description
    headings = _aggregate_text_lists(
        [snapshot.headings for snapshot in page_snapshots],
        limit=item_limit,
        min_length=2,
    )
    paragraphs = _aggregate_text_lists(
        [snapshot.paragraphs for snapshot in page_snapshots],
        limit=item_limit,
        min_length=30,
    )
    images = _aggregate_images([snapshot.images for snapshot in page_snapshots], item_limit)
    links = _aggregate_links([snapshot.links for snapshot in page_snapshots], item_limit)
    tables = _aggregate_tables([snapshot.tables for snapshot in page_snapshots], 8)
    meta = _aggregate_meta([snapshot.meta for snapshot in page_snapshots])
    meta.append(ScrapedMeta(key="pagination:pages_scraped", value=str(len(page_snapshots))))
    meta.append(ScrapedMeta(key="pagination:mode", value=request.pagination_mode))

    combined_raw_result = _combine_raw_results(page_snapshots)
    classification = classify_scrape(
        url=page_snapshots[0].url,
        final_url=page_snapshots[-1].final_url,
        title=title,
        description=description,
        headings=headings,
        paragraphs=paragraphs,
        images=images,
        links=links,
        tables=tables,
        meta=meta,
        raw_result=combined_raw_result,
    )

    pagination = PaginationReport(
        mode=request.pagination_mode,
        strategy=strategy,
        page_limit=request.page_limit,
        pages_requested=pages_requested,
        pages_scraped=len(page_snapshots),
        has_pagination=has_pagination or len(page_snapshots) > 1,
        supports_infinite_scroll=supports_infinite_scroll,
        next_url=page_snapshots[-1].next_url,
        stopped_reason=stopped_reason,
        visited_urls=visited_urls,
        candidates=candidates[:12],
        page_summaries=[
            PaginationPageSummary(
                page_number=snapshot.page_number,
                url=snapshot.url,
                final_url=snapshot.final_url,
                title=snapshot.title,
                status_code=snapshot.status_code,
                headings=len(snapshot.headings),
                paragraphs=len(snapshot.paragraphs),
                images=len(snapshot.images),
                links=len(snapshot.links),
                tables=len(snapshot.tables),
            )
            for snapshot in page_snapshots
        ],
    )

    return ScrapeResponse(
        url=page_snapshots[0].url,
        final_url=page_snapshots[-1].final_url,
        title=title,
        description=description,
        headings=headings,
        paragraphs=paragraphs,
        images=images,
        links=links,
        tables=tables,
        meta=meta,
        status_code=page_snapshots[0].status_code,
        robots=RobotsReport(
            url=robots.url,
            allowed=robots.allowed,
            status=robots.status,
        ),
        classification=classification,
        pagination=pagination,
        datasets=merge_datasets([snapshot.datasets for snapshot in page_snapshots]),
        scraped_at=datetime.now(UTC),
    )


def normalize_pagination_candidates(items: list[dict[str, Any]]) -> list[PaginationCandidate]:
    candidates: list[PaginationCandidate] = []
    seen: set[tuple[str, str, str]] = set()

    for item in items:
        kind = clean_text(item.get("kind", "")).lower()
        if kind not in {"next", "numbered", "load_more"}:
            continue

        label = clean_text(item.get("label", ""), 120) or kind.replace("_", " ").title()
        href = normalize_url(clean_text(item.get("href", ""))) or None
        selector = clean_text(item.get("selector", ""), 240) or None
        raw_page_number = item.get("pageNumber")
        page_number: int | None
        try:
            page_number = int(raw_page_number) if raw_page_number is not None else None
        except (TypeError, ValueError):
            page_number = None

        key = (kind, href or "", label)
        if key in seen:
            continue
        seen.add(key)

        candidates.append(
            PaginationCandidate(
                kind=kind,
                label=label,
                href=href,
                selector=selector,
                page_number=page_number,
                current=bool(item.get("current")),
                disabled=bool(item.get("disabled")),
            )
        )

        if len(candidates) >= 12:
            break

    return candidates


def merge_pagination_candidates(
    existing: list[PaginationCandidate],
    incoming: list[PaginationCandidate],
) -> list[PaginationCandidate]:
    merged = list(existing)
    seen = {(item.kind, item.href or "", item.label) for item in merged}

    for item in incoming:
        key = (item.kind, item.href or "", item.label)
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
        if len(merged) >= 12:
            break

    return merged


def select_next_candidate(
    candidates: list[PaginationCandidate],
    visited_lookup: set[str],
) -> PaginationCandidate | None:
    next_candidates = [
        candidate
        for candidate in candidates
        if candidate.kind == "next"
        and not candidate.disabled
        and candidate.href
        and candidate.href not in visited_lookup
    ]
    if next_candidates:
        return next_candidates[0]

    current_page_number = max(
        (
            candidate.page_number or 0
            for candidate in candidates
            if candidate.kind == "numbered" and candidate.current
        ),
        default=0,
    )
    numbered_candidates = sorted(
        (
            candidate
            for candidate in candidates
            if candidate.kind == "numbered"
            and not candidate.disabled
            and candidate.href
            and candidate.href not in visited_lookup
            and (candidate.page_number or 0) > current_page_number
        ),
        key=lambda item: item.page_number or 0,
    )
    if numbered_candidates:
        return numbered_candidates[0]

    return None


def _combine_raw_results(page_snapshots: list[PageSnapshot]) -> dict[str, Any]:
    schema_types: list[str] = []
    seen_schema_types: set[str] = set()
    counts = {
        "articleCount": 0,
        "codeBlockCount": 0,
        "formCount": 0,
        "navLinkCount": 0,
        "timeCount": 0,
        "videoEmbedCount": 0,
        "priceMentionCount": 0,
    }

    for snapshot in page_snapshots:
        analysis = snapshot.raw_result.get("analysis", {})
        for item in analysis.get("schemaTypes", []):
            normalized = clean_text(item)
            if normalized and normalized not in seen_schema_types:
                seen_schema_types.add(normalized)
                schema_types.append(normalized)

        raw_counts = analysis.get("counts", {})
        for key in counts:
            try:
                counts[key] += max(int(raw_counts.get(key, 0)), 0)
            except (TypeError, ValueError):
                continue

    return {
        "title": page_snapshots[0].title,
        "description": page_snapshots[0].description,
        "headings": _aggregate_text_lists([snapshot.headings for snapshot in page_snapshots], 240, 2),
        "paragraphs": _aggregate_text_lists([snapshot.paragraphs for snapshot in page_snapshots], 240, 30),
        "links": [
            {"href": link.href, "text": link.text}
            for link in _aggregate_links([snapshot.links for snapshot in page_snapshots], 240)
        ],
        "images": [
            {"src": image.src, "alt": image.alt}
            for image in _aggregate_images([snapshot.images for snapshot in page_snapshots], 240)
        ],
        "tables": [
            {"caption": table.caption, "rows": table.rows}
            for table in _aggregate_tables([snapshot.tables for snapshot in page_snapshots], 8)
        ],
        "meta": [
            {"key": item.key, "value": item.value}
            for item in _aggregate_meta([snapshot.meta for snapshot in page_snapshots])
        ],
        "analysis": {
            "schemaTypes": schema_types,
            "counts": counts,
        },
    }


def _aggregate_text_lists(
    groups: list[list[str]],
    limit: int,
    min_length: int,
) -> list[str]:
    seen: set[str] = set()
    results: list[str] = []

    for group in groups:
        for item in group:
            text = clean_text(item)
            if len(text) < min_length or text in seen:
                continue
            seen.add(text)
            results.append(text)
            if len(results) >= limit:
                return results

    return results


def _aggregate_images(groups: list[list[ScrapedImage]], limit: int) -> list[ScrapedImage]:
    seen: set[tuple[str, str]] = set()
    results: list[ScrapedImage] = []

    for group in groups:
        for item in group:
            key = (item.src, item.alt)
            if key in seen:
                continue
            seen.add(key)
            results.append(item)
            if len(results) >= limit:
                return results

    return results


def _aggregate_links(groups: list[list[ScrapedLink]], limit: int) -> list[ScrapedLink]:
    seen: set[tuple[str, str]] = set()
    results: list[ScrapedLink] = []

    for group in groups:
        for item in group:
            key = (item.href, item.text)
            if key in seen:
                continue
            seen.add(key)
            results.append(item)
            if len(results) >= limit:
                return results

    return results


def _aggregate_tables(groups: list[list[ScrapedTable]], limit: int) -> list[ScrapedTable]:
    results: list[ScrapedTable] = []
    seen: set[tuple[str | None, tuple[tuple[str, ...], ...]]] = set()

    for group in groups:
        for item in group:
            key = (item.caption, tuple(tuple(row) for row in item.rows))
            if key in seen:
                continue
            seen.add(key)
            results.append(item)
            if len(results) >= limit:
                return results

    return results


def _aggregate_meta(groups: list[list[ScrapedMeta]]) -> list[ScrapedMeta]:
    seen: set[tuple[str, str]] = set()
    results: list[ScrapedMeta] = []

    for group in groups:
        for item in group:
            key = (item.key, item.value)
            if key in seen:
                continue
            seen.add(key)
            results.append(item)
            if len(results) >= 80:
                return results

    return results


def _resolve_title(raw_result: dict[str, Any], final_url: str) -> str:
    title = clean_text(raw_result.get("title", ""))
    if title:
        return title

    headings = _dedupe_texts(raw_result.get("headings", []), 1, 2)
    if headings:
        return headings[0]

    return final_url


def _resolve_description(raw_result: dict[str, Any]) -> str:
    description = clean_text(raw_result.get("description", ""))
    if description:
        return description

    paragraphs = _dedupe_texts(raw_result.get("paragraphs", []), 1, 30)
    if paragraphs:
        return paragraphs[0]

    return ""


def _normalize_images(items: list[dict[str, Any]], limit: int) -> list[ScrapedImage]:
    seen: set[tuple[str, str]] = set()
    results: list[ScrapedImage] = []

    for item in items:
        src = clean_text(item.get("src", ""))
        alt = clean_text(item.get("alt", ""))
        if not src:
            continue

        key = (src, alt)
        if key in seen:
            continue

        seen.add(key)
        results.append(ScrapedImage(src=src, alt=alt))
        if len(results) >= limit:
            break

    return results


def _normalize_links(items: list[dict[str, Any]], limit: int) -> list[ScrapedLink]:
    seen: set[tuple[str, str]] = set()
    results: list[ScrapedLink] = []

    for item in items:
        href = normalize_url(clean_text(item.get("href", "")))
        text = clean_text(item.get("text", "")) or href

        if not href.startswith(("http://", "https://")):
            continue

        key = (href, text)
        if key in seen:
            continue

        seen.add(key)
        results.append(ScrapedLink(href=href, text=text))
        if len(results) >= limit:
            break

    return results


def _normalize_tables(items: list[dict[str, Any]]) -> list[ScrapedTable]:
    tables: list[ScrapedTable] = []

    for item in items[:5]:
        rows = [
            [clean_text(cell, 200) for cell in row if clean_text(cell, 200)]
            for row in item.get("rows", [])[:25]
        ]
        rows = [row for row in rows if row]
        if not rows:
            continue

        tables.append(
            ScrapedTable(
                caption=clean_text(item.get("caption", "")) or None,
                rows=rows,
            )
        )

    return tables


def _normalize_meta(
    items: list[dict[str, Any]],
    robots: RobotsCheckResult,
    status_code: int | None,
) -> list[ScrapedMeta]:
    seen: set[tuple[str, str]] = set()
    meta_items: list[ScrapedMeta] = []

    for item in items:
        key = clean_text(item.get("key", ""), 80)
        value = clean_text(item.get("value", ""), 300)
        if not key or not value:
            continue

        pair = (key, value)
        if pair in seen:
            continue

        seen.add(pair)
        meta_items.append(ScrapedMeta(key=key, value=value))
        if len(meta_items) >= 40:
            break

    meta_items.extend(
        [
            ScrapedMeta(key="robots:url", value=robots.url),
            ScrapedMeta(key="robots:status", value=robots.status),
            ScrapedMeta(
                key="response:status",
                value=str(status_code) if status_code is not None else "unknown",
            ),
        ]
    )

    return meta_items


def _dedupe_texts(items: list[Any], limit: int, min_length: int) -> list[str]:
    seen: set[str] = set()
    results: list[str] = []

    for item in items:
        text = clean_text(item)
        if len(text) < min_length or text in seen:
            continue

        seen.add(text)
        results.append(text)
        if len(results) >= limit:
            break

    return results


def normalize_url(value: str) -> str:
    return urldefrag(clean_text(value, 400)).url


def clean_text(value: Any, max_length: int = 400) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        return ""

    return text[:max_length]
