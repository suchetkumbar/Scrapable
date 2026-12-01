from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import User
from backend.app.repositories import users as user_repo
from backend.app.services.auth import SESSION_COOKIE
from backend.app.services.runtime import AppServices

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_HEADER = "x-requested-with"

# Declared so the OpenAPI docs offer an "Authorize" button for API keys.
bearer_scheme = HTTPBearer(auto_error=False, description="An API key from Account > API keys.")


def get_services(request: Request) -> AppServices:
    services: AppServices = request.app.state.services
    return services


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with get_services(request).db.session() as session:
        yield session


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


ServicesDep = Annotated[AppServices, Depends(get_services)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


@dataclass(frozen=True)
class Principal:
    user: User
    via: Literal["session", "api_key"]
    session_id: str | None = None


async def get_principal(
    request: Request,
    session: SessionDep,
    services: ServicesDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Principal | None:
    if credentials is not None:
        found = await user_repo.resolve_api_key(session, credentials.credentials)
        if found is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="This API key is invalid or has been revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return Principal(user=found[0], via="api_key")

    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    resolved = await user_repo.resolve_session(session, token, days=services.settings.session_days)
    if resolved is None:
        return None
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != "scrapable":
        # Browsers can't send this header cross-site without a CORS preflight, which our origin
        # allowlist rejects, so it blocks cross-site request forgery on cookie-authenticated calls.
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing X-Requested-With header.")
    user, user_session = resolved
    return Principal(user=user, via="session", session_id=user_session.id)


async def require_principal(principal: Annotated[Principal | None, Depends(get_principal)]) -> Principal:
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


async def require_user(principal: Annotated[Principal, Depends(require_principal)]) -> User:
    return principal.user


OptionalPrincipalDep = Annotated[Principal | None, Depends(get_principal)]
PrincipalDep = Annotated[Principal, Depends(require_principal)]
UserDep = Annotated[User, Depends(require_user)]
