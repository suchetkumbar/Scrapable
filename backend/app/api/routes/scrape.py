import asyncio
import contextlib
import json
import time
from collections.abc import AsyncIterator
from datetime import timedelta
from math import ceil

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse

from backend.app.api.deps import ServicesDep, SessionDep, UserDep
from backend.app.db.base import utcnow
from backend.app.repositories import jobs as job_repo
from backend.app.repositories import recipes as recipe_repo
from backend.app.repositories import users as user_repo
from backend.app.schemas.scrape import ActiveJobsResponse, ScrapeJobStatusResponse, ScrapeRequest
from backend.app.services.scraper import requested_page_target
from backend.app.services.url_safety import UnsafeUrlError

router = APIRouter(prefix="/scrape", tags=["scrape"])

JOB_NOT_FOUND = "Scrape job was not found."
# Streams re-check the database at least this often, so updates from separate worker processes
# still arrive when no in-process notification does.
STREAM_POLL_SECONDS = 1.0
STREAM_HEARTBEAT_SECONDS = 15.0


@router.post(
    "/jobs",
    response_model=ScrapeJobStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={400: {"description": "Unsafe or invalid URL"}, 429: {"description": "Rate limited"}},
)
async def create_scrape_job(
    request: ScrapeRequest,
    response: Response,
    services: ServicesDep,
    session: SessionDep,
    user: UserDep,
) -> ScrapeJobStatusResponse:
    try:
        await services.guard.validate_async(str(request.url))
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if request.recipe_id and request.recipe:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Send either recipeId or recipe, not both.",
        )
    if request.recipe_id:
        saved = await recipe_repo.get_recipe(session, request.recipe_id, owner_id=user.id)
        if saved is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe was not found.")
        request = request.model_copy(update={"recipe": recipe_repo.to_spec(saved)})

    retry_after = services.job_rate_limiter.hit(user.id)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many scrape requests. Please slow down.",
            headers={"Retry-After": str(max(ceil(retry_after), 1))},
        )

    settings = services.settings
    if not request.preview:
        used = await user_repo.scrapes_since(session, user.id, utcnow() - timedelta(days=1))
        if used >= settings.daily_scrape_quota:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"You've used your {settings.daily_scrape_quota} scrapes for the last 24 hours.",
                headers={"Retry-After": "3600"},
            )
    if await job_repo.count_active(session) >= settings.max_pending_jobs:
        raise _capacity_error("The scraper is at capacity. Please try again in a minute.")
    if await job_repo.count_active(session, owner_id=user.id) >= settings.max_active_jobs_per_client:
        raise _capacity_error(
            "You already have the maximum number of scrapes running. Wait for one to finish or cancel it."
        )

    job = await job_repo.create_job(
        session,
        request=request,
        client_id=f"{'preview' if request.preview else 'user'}:{user.id}",
        owner_id=user.id,
        pages_target=requested_page_target(request.pagination_mode, request.page_limit),
    )
    if services.worker is not None:
        services.worker.wake()

    response.headers["Location"] = f"{settings.api_prefix}/scrape/jobs/{job.id}"
    return job_repo.to_status(job)


@router.get("/jobs", response_model=ActiveJobsResponse)
async def list_active_jobs(session: SessionDep, user: UserDep) -> ActiveJobsResponse:
    """Your queued and running jobs, newest first."""
    jobs = await job_repo.list_active(session, owner_id=user.id)
    return ActiveJobsResponse(items=[job_repo.to_status(job) for job in jobs])


@router.get("/jobs/{job_id}", response_model=ScrapeJobStatusResponse)
async def get_scrape_job(job_id: str, session: SessionDep, user: UserDep) -> ScrapeJobStatusResponse:
    if await job_repo.get_owned_job(session, job_id, user.id) is None:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND)
    job_status = await job_repo.get_status(session, job_id, include_result=True)
    if job_status is None:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND)
    return job_status


@router.post("/jobs/{job_id}/cancel", response_model=ScrapeJobStatusResponse)
async def cancel_scrape_job(
    job_id: str, services: ServicesDep, session: SessionDep, user: UserDep
) -> ScrapeJobStatusResponse:
    if await job_repo.get_owned_job(session, job_id, user.id) is None:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND)
    job = await job_repo.request_cancel(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND)
    if job.state == "running" and services.worker is not None:
        services.worker.cancel(job_id)
    services.events.notify(job_id)
    return job_repo.to_status(job)


@router.get(
    "/jobs/{job_id}/events",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/event-stream": {}},
            "description": (
                "Server-Sent Events. Each `status` event carries a ScrapeJobStatusResponse without the "
                "result; an `end` event follows the terminal status. Fetch the job for the result."
            ),
        },
        404: {"description": "Job not found"},
    },
)
async def stream_scrape_job(
    job_id: str, request: Request, services: ServicesDep, session: SessionDep, user: UserDep
) -> StreamingResponse:
    if await job_repo.get_owned_job(session, job_id, user.id) is None:
        raise HTTPException(status_code=404, detail=JOB_NOT_FOUND)

    async def events() -> AsyncIterator[str]:
        last_payload: str | None = None
        last_sent = time.monotonic()
        yield "retry: 2000\n\n"
        with services.events.subscribe(job_id) as changed:
            while not await request.is_disconnected():
                changed.clear()
                async with services.db.session() as session:
                    job_status = await job_repo.get_status(session, job_id)
                if job_status is None:
                    break

                payload = job_status.model_dump_json()
                if payload != last_payload:
                    last_payload, last_sent = payload, time.monotonic()
                    yield f"event: status\ndata: {payload}\n\n"
                elif time.monotonic() - last_sent >= STREAM_HEARTBEAT_SECONDS:
                    last_sent = time.monotonic()
                    yield ": keep-alive\n\n"

                if job_status.state in job_repo.TERMINAL_STATES:
                    yield f"event: end\ndata: {json.dumps({'state': job_status.state})}\n\n"
                    break

                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(changed.wait(), timeout=STREAM_POLL_SECONDS)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _capacity_error(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": "30"},
    )
