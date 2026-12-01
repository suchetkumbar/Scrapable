from datetime import UTC, datetime

from fastapi import APIRouter

from backend.app.api.deps import ServicesDep, SessionDep
from backend.app.repositories import jobs as job_repo
from backend.app.schemas.system import BrowserStatus, CapacityStatus, Features, HealthResponse
from backend.app.services.playwright_runtime import inspect_playwright

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def get_health(services: ServicesDep, session: SessionDep) -> HealthResponse:
    settings = services.settings
    runtime = inspect_playwright(settings.playwright_browser)
    counts = await job_repo.count_by_state(session)

    return HealthResponse(
        service=settings.app_name,
        status="ok" if runtime.installed else "degraded",
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        browser=BrowserStatus(browser=runtime.browser, installed=runtime.installed),
        capacity=CapacityStatus(
            max_concurrent_jobs=settings.max_concurrent_jobs,
            running_jobs=counts.get("running", 0),
            queued_jobs=counts.get("queued", 0),
        ),
        features=Features(email_notifications=services.notifier.email_enabled),
    )
