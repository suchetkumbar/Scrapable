from datetime import datetime
from typing import Literal

from pydantic import Field, HttpUrl

from backend.app.schemas.base import ApiModel
from backend.app.schemas.datasets import Dataset, RecipeSpec

PaginationMode = Literal["current", "next", "all"]
JobState = Literal["queued", "running", "completed", "failed", "cancelled"]


class ScrapeRequest(ApiModel):
    url: HttpUrl
    timeout_ms: int = Field(default=30000, ge=5000, le=120000)
    render_delay_ms: int = Field(default=1200, ge=0, le=10000)
    max_items: int = Field(default=80, ge=10, le=250)
    pagination_mode: PaginationMode = "current"
    page_limit: int = Field(default=3, ge=1, le=10)
    enable_infinite_scroll: bool = True
    detect_lists: bool = Field(
        default=True, description="Find repeated items (cards, rows, listings) automatically."
    )
    recipe_id: str | None = Field(default=None, max_length=36, description="Apply a saved recipe.")
    preview: bool = Field(
        default=False,
        description="A test run, such as from the recipe editor: hidden from history, deleted after a day.",
    )
    recipe: RecipeSpec | None = Field(
        default=None,
        description="Apply an unsaved recipe (for testing). Filled in by the server from recipeId.",
    )


class ScrapedImage(ApiModel):
    src: str
    alt: str


class ScrapedLink(ApiModel):
    href: str
    text: str


class ScrapedMeta(ApiModel):
    key: str
    value: str


class ScrapedTable(ApiModel):
    caption: str | None = None
    rows: list[list[str]]


class RobotsReport(ApiModel):
    url: str
    allowed: bool
    status: str


class ClassificationAlternative(ApiModel):
    key: str
    label: str
    confidence: float = Field(ge=0, le=1)


class ClassificationReport(ApiModel):
    key: str
    label: str
    confidence: float = Field(ge=0, le=1)
    heuristic_score: float = Field(ge=0)
    semantic_score: float = Field(ge=0)
    rationale: list[str]
    alternatives: list[ClassificationAlternative]


class PaginationCandidate(ApiModel):
    kind: Literal["next", "numbered", "load_more"]
    label: str
    href: str | None = None
    selector: str | None = None
    page_number: int | None = None
    current: bool = False
    disabled: bool = False


class PaginationPageSummary(ApiModel):
    page_number: int
    url: str
    final_url: str
    title: str
    status_code: int | None
    headings: int
    paragraphs: int
    images: int
    links: int
    tables: int


class PaginationReport(ApiModel):
    mode: PaginationMode
    strategy: str
    page_limit: int
    pages_requested: int
    pages_scraped: int
    has_pagination: bool
    supports_infinite_scroll: bool
    next_url: str | None = None
    stopped_reason: str | None = None
    visited_urls: list[str]
    candidates: list[PaginationCandidate]
    page_summaries: list[PaginationPageSummary]


class ScrapeResponse(ApiModel):
    url: str
    final_url: str
    title: str
    description: str
    headings: list[str]
    paragraphs: list[str]
    images: list[ScrapedImage]
    links: list[ScrapedLink]
    tables: list[ScrapedTable]
    meta: list[ScrapedMeta]
    status_code: int | None
    robots: RobotsReport
    classification: ClassificationReport
    pagination: PaginationReport
    datasets: list[Dataset] = Field(default_factory=list)
    scraped_at: datetime


class ScrapeJobStatusResponse(ApiModel):
    job_id: str
    url: str
    state: JobState
    progress: int = Field(ge=0, le=100)
    stage: str
    mode: PaginationMode
    pages_completed: int = Field(ge=0)
    pages_target: int = Field(ge=1)
    error: str | None = None
    result_id: str | None = None
    result: ScrapeResponse | None = Field(
        default=None,
        description="Included by GET /scrape/jobs/{id} once the job has completed; omitted from events.",
    )
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime


class StoredResultResponse(ApiModel):
    id: str
    job_id: str
    created_at: datetime
    recipe_id: str | None = Field(default=None, description="The saved recipe this scrape used, if any.")
    monitor_id: str | None = Field(default=None, description="The monitor that produced this result, if any.")
    result: ScrapeResponse


class ResultSummary(ApiModel):
    id: str
    job_id: str
    url: str
    final_url: str
    title: str
    description: str
    category_key: str
    category_label: str
    status_code: int | None
    pages_scraped: int
    created_at: datetime


class CategoryCount(ApiModel):
    key: str
    label: str
    count: int


class ResultListResponse(ApiModel):
    items: list[ResultSummary]
    next_cursor: str | None
    total: int = Field(description="Results matching the search and category filters.")
    categories: list[CategoryCount] = Field(
        description="Counts per category for the current search, ignoring the category filter."
    )


class ActiveJobsResponse(ApiModel):
    items: list[ScrapeJobStatusResponse]
