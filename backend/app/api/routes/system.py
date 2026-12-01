from datetime import UTC, datetime

from fastapi import APIRouter

from backend.app.api.deps import ServicesDep
from backend.app.schemas.system import BrowserStatus, CapacityStatus, HealthResponse
from backend.app.services.playwright_runtime import inspect_playwright

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def get_health(services: ServicesDep) -> HealthResponse:
    settings = services.settings
    runtime = inspect_playwright(settings.playwright_browser)
    stats = services.jobs.stats()

    return HealthResponse(
        service=settings.app_name,
        status="ok" if runtime.installed else "degraded",
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        browser=BrowserStatus(browser=runtime.browser, installed=runtime.installed),
        capacity=CapacityStatus(
            max_concurrent_jobs=services.jobs.max_concurrent_jobs,
            running_jobs=stats["running"],
            queued_jobs=stats["queued"],
        ),
    )
