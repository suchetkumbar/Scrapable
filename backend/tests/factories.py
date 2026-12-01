from datetime import UTC, datetime

from backend.app.schemas.scrape import (
    ClassificationReport,
    PaginationReport,
    RobotsReport,
    ScrapeResponse,
)


def make_response(url: str = "https://example.com/") -> ScrapeResponse:
    return ScrapeResponse(
        url=url,
        final_url=url,
        title="Example",
        description="Example description",
        headings=["Example"],
        paragraphs=[],
        images=[],
        links=[],
        tables=[],
        meta=[],
        status_code=200,
        robots=RobotsReport(url=f"{url}robots.txt", allowed=True, status="parsed"),
        classification=ClassificationReport(
            key="general",
            label="General website",
            confidence=0.52,
            heuristic_score=0,
            semantic_score=0,
            rationale=[],
            alternatives=[],
        ),
        pagination=PaginationReport(
            mode="current",
            strategy="single_page",
            page_limit=1,
            pages_requested=1,
            pages_scraped=1,
            has_pagination=False,
            supports_infinite_scroll=False,
            visited_urls=[url],
            candidates=[],
            page_summaries=[],
        ),
        scraped_at=datetime.now(UTC),
    )
