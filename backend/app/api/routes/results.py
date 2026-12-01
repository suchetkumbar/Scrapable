from fastapi import APIRouter, HTTPException

from backend.app.api.deps import SessionDep
from backend.app.repositories import jobs as job_repo
from backend.app.schemas.scrape import ScrapeResponse, StoredResultResponse

router = APIRouter(prefix="/results", tags=["results"])


@router.get("/{result_id}", response_model=StoredResultResponse)
async def get_result(result_id: str, session: SessionDep) -> StoredResultResponse:
    stored = await job_repo.get_result(session, result_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Result was not found.")
    return StoredResultResponse(
        id=stored.id,
        job_id=stored.job_id,
        created_at=stored.created_at,
        result=ScrapeResponse.model_validate(stored.data),
    )
