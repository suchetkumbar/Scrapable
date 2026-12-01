from typing import Annotated

from fastapi import Depends, Request

from backend.app.services.runtime import AppServices


def get_services(request: Request) -> AppServices:
    services: AppServices = request.app.state.services
    return services


def get_client_id(request: Request) -> str:
    # Accounts replace this in Milestone 6; until then the client IP identifies callers.
    return request.client.host if request.client else "unknown"


ServicesDep = Annotated[AppServices, Depends(get_services)]
ClientIdDep = Annotated[str, Depends(get_client_id)]
