from math import ceil

from fastapi import APIRouter, HTTPException, Response, status

from backend.app.api.deps import ClientIdDep, ServicesDep
from backend.app.schemas.scrape import ScrapeJobStatusResponse, ScrapeRequest
from backend.app.services.scrape_jobs import JobCapacityError, JobNotFoundError
from backend.app.services.url_safety import UnsafeUrlError

router = APIRouter(prefix="/scrape", tags=["scrape"])

JOB_NOT_FOUND = "Scrape job was not found."


@router.post(
    "/jobs",
    response_model=ScrapeJobStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={400: {"description": "Unsafe or invalid URL"}, 429: {"description": "Rate limited"}},
)
def create_scrape_job(
    request: ScrapeRequest,
    response: Response,
    services: ServicesDep,
    client_id: ClientIdDep,
) -> ScrapeJobStatusResponse:
    try:
        services.scraper_deps.guard.validate(str(request.url))
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    retry_after = services.job_rate_limiter.hit(client_id)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many scrape requests. Please slow down.",
            headers={"Retry-After": str(max(ceil(retry_after), 1))},
        )

    try:
        job = services.jobs.create_job(request, client_id)
    except JobCapacityError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": "30"},
        ) from exc

    response.headers["Location"] = f"{services.settings.api_prefix}/scrape/jobs/{job.job_id}"
    return job


@router.get("/jobs/{job_id}", response_model=ScrapeJobStatusResponse)
def get_scrape_job(
    job_id: str,
    services: ServicesDep,
) -> ScrapeJobStatusResponse:
    try:
        return services.jobs.get_job(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND) from exc


@router.post("/jobs/{job_id}/cancel", response_model=ScrapeJobStatusResponse)
def cancel_scrape_job(
    job_id: str,
    services: ServicesDep,
) -> ScrapeJobStatusResponse:
    try:
        return services.jobs.cancel_job(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND) from exc
