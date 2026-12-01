from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services.runtime import AppServices


def get_services(request: Request) -> AppServices:
    services: AppServices = request.app.state.services
    return services


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with get_services(request).db.session() as session:
        yield session


def get_client_id(request: Request) -> str:
    # Accounts replace this in Milestone 6; until then the client IP identifies callers.
    return request.client.host if request.client else "unknown"


ServicesDep = Annotated[AppServices, Depends(get_services)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
ClientIdDep = Annotated[str, Depends(get_client_id)]
