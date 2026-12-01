from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from backend.app.api.deps import SessionDep, UserDep
from backend.app.repositories import jobs as job_repo
from backend.app.repositories import results as result_repo
from backend.app.schemas.scrape import (
    CategoryCount,
    ResultListResponse,
    ResultSummary,
    ScrapeResponse,
    StoredResultResponse,
)

router = APIRouter(prefix="/results", tags=["results"])

RESULT_NOT_FOUND = "Result was not found."


@router.get("", response_model=ResultListResponse)
async def list_results(
    session: SessionDep,
    user: UserDep,
    q: Annotated[str | None, Query(max_length=200, description="Search titles and URLs")] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> ResultListResponse:
    try:
        page = await result_repo.list_results(
            session, owner_id=user.id, query=q, category=category, limit=limit, cursor=cursor
        )
    except result_repo.InvalidCursorError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    categories = await result_repo.category_counts(session, owner_id=user.id, query=q)
    return ResultListResponse(
        items=[ResultSummary.model_validate(item, from_attributes=True) for item in page.items],
        next_cursor=page.next_cursor,
        total=page.total,
        categories=[CategoryCount(key=key, label=label, count=count) for key, label, count in categories],
    )


@router.get("/{result_id}", response_model=StoredResultResponse)
async def get_result(result_id: str, session: SessionDep, user: UserDep) -> StoredResultResponse:
    stored = await job_repo.get_result(session, result_id, owner_id=user.id)
    if stored is None:
        raise HTTPException(status_code=404, detail=RESULT_NOT_FOUND)
    job = await job_repo.get_job(session, stored.job_id)
    return StoredResultResponse(
        id=stored.id,
        job_id=stored.job_id,
        created_at=stored.created_at,
        recipe_id=job.options.get("recipe_id") if job else None,
        monitor_id=stored.monitor_id,
        result=ScrapeResponse.model_validate(stored.data),
    )


@router.delete("/{result_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_result(result_id: str, session: SessionDep, user: UserDep) -> Response:
    if not await result_repo.delete_result(session, result_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail=RESULT_NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
