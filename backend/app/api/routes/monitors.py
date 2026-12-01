from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from backend.app.api.deps import ServicesDep, SessionDep, UserDep
from backend.app.db.models import Monitor
from backend.app.repositories import monitors as monitor_repo
from backend.app.repositories import recipes as recipe_repo
from backend.app.schemas.monitors import (
    MonitorInput,
    MonitorListResponse,
    MonitorResponse,
    MonitorRunListResponse,
    MonitorRunResponse,
    NotificationTestResponse,
)
from backend.app.services.runtime import AppServices
from backend.app.services.url_safety import UnsafeUrlError

router = APIRouter(prefix="/monitors", tags=["monitors"])

MONITOR_NOT_FOUND = "Monitor was not found."


async def _validate(data: MonitorInput, services: AppServices, session: SessionDep, owner_id: str) -> None:
    settings = services.settings
    if data.interval_minutes < settings.monitor_min_interval_minutes:
        raise HTTPException(
            status_code=422,
            detail=f"Checks can run at most every {settings.monitor_min_interval_minutes} minutes.",
        )
    try:
        await services.guard.validate_async(str(data.url))
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if data.webhook_url:
        try:
            await services.guard.validate_async(str(data.webhook_url))
        except UnsafeUrlError as exc:
            raise HTTPException(status_code=400, detail=f"Webhook address refused: {exc}") from exc
    if data.recipe_id and await recipe_repo.get_recipe(session, data.recipe_id, owner_id=owner_id) is None:
        raise HTTPException(status_code=404, detail="Recipe was not found.")


async def _require(session: SessionDep, monitor_id: str, owner_id: str) -> Monitor:
    monitor = await monitor_repo.get_monitor(session, monitor_id, owner_id=owner_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail=MONITOR_NOT_FOUND)
    return monitor


@router.get("", response_model=MonitorListResponse)
async def list_monitors(session: SessionDep, user: UserDep) -> MonitorListResponse:
    monitors = await monitor_repo.list_monitors(session, owner_id=user.id)
    return MonitorListResponse(
        items=[await monitor_repo.to_response(session, monitor) for monitor in monitors]
    )


@router.post("", response_model=MonitorResponse, status_code=status.HTTP_201_CREATED)
async def create_monitor(
    data: MonitorInput, services: ServicesDep, session: SessionDep, user: UserDep
) -> MonitorResponse:
    await _validate(data, services, session, user.id)
    if await monitor_repo.count_monitors(session, owner_id=user.id) >= services.settings.max_monitors:
        raise HTTPException(status_code=429, detail="You've reached the monitor limit for your account.")
    monitor = await monitor_repo.create_monitor(session, data, owner_id=user.id)
    if services.worker is not None:
        services.worker.wake_scheduler()
    return await monitor_repo.to_response(session, monitor)


@router.get("/{monitor_id}", response_model=MonitorResponse)
async def get_monitor(monitor_id: str, session: SessionDep, user: UserDep) -> MonitorResponse:
    return await monitor_repo.to_response(session, await _require(session, monitor_id, user.id))


@router.put("/{monitor_id}", response_model=MonitorResponse)
async def update_monitor(
    monitor_id: str, data: MonitorInput, services: ServicesDep, session: SessionDep, user: UserDep
) -> MonitorResponse:
    monitor = await _require(session, monitor_id, user.id)
    await _validate(data, services, session, user.id)
    monitor = await monitor_repo.update_monitor(session, monitor, data)
    if services.worker is not None:
        services.worker.wake_scheduler()
    return await monitor_repo.to_response(session, monitor)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(monitor_id: str, session: SessionDep, user: UserDep) -> Response:
    await monitor_repo.delete_monitor(session, await _require(session, monitor_id, user.id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{monitor_id}/run",
    response_model=MonitorRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={409: {"description": "A check is already running"}},
)
async def run_monitor_now(
    monitor_id: str, services: ServicesDep, session: SessionDep, user: UserDep
) -> MonitorRunResponse:
    await _require(session, monitor_id, user.id)
    try:
        await monitor_repo.start_run(session, monitor_id)
    except monitor_repo.MonitorBusyError as exc:
        raise HTTPException(status_code=409, detail="A check for this monitor is already running.") from exc
    if services.worker is not None:
        services.worker.wake()
    runs, _ = await monitor_repo.list_runs(session, monitor_id, limit=1)
    return monitor_repo.run_to_response(runs[0])


@router.get("/{monitor_id}/runs", response_model=MonitorRunListResponse)
async def list_runs(
    monitor_id: str,
    session: SessionDep,
    user: UserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> MonitorRunListResponse:
    await _require(session, monitor_id, user.id)
    try:
        runs, next_cursor = await monitor_repo.list_runs(session, monitor_id, limit=limit, cursor=cursor)
    except monitor_repo.InvalidCursorError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return MonitorRunListResponse(
        items=[monitor_repo.run_to_response(run) for run in runs], next_cursor=next_cursor
    )


@router.post("/{monitor_id}/test-notification", response_model=NotificationTestResponse)
async def test_notification(
    monitor_id: str, services: ServicesDep, session: SessionDep, user: UserDep
) -> NotificationTestResponse:
    monitor = await _require(session, monitor_id, user.id)
    if not monitor.webhook_url and not monitor.email:
        raise HTTPException(status_code=422, detail="Add a webhook or an email address first.")
    outcomes = await services.notifier.send(
        monitor_repo.make_test_alert(monitor, services.settings),
        webhook_url=monitor.webhook_url,
        email=monitor.email,
    )
    return NotificationTestResponse(channels=outcomes)
