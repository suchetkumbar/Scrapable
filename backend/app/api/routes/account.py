"""The signed-in person's profile, password, API keys, usage and account deletion."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.app.api.deps import PrincipalDep, ServicesDep, SessionDep, UserDep
from backend.app.api.routes.auth import user_response
from backend.app.db.base import utcnow
from backend.app.db.models import ApiKey, Monitor, Recipe
from backend.app.repositories import users as user_repo
from backend.app.schemas.auth import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyListResponse,
    ApiKeyResponse,
    ChangePasswordRequest,
    DeleteAccountRequest,
    UpdateProfileRequest,
    UsageResponse,
    UserResponse,
)
from backend.app.services.auth import SESSION_COOKIE, hash_password, verify_password

router = APIRouter(prefix="/account", tags=["account"])


def _key_response(key: ApiKey) -> ApiKeyResponse:
    return ApiKeyResponse(
        id=key.id, name=key.name, prefix=key.prefix, created_at=key.created_at, last_used_at=key.last_used_at
    )


@router.patch("", response_model=UserResponse)
async def update_profile(data: UpdateProfileRequest, user: UserDep, session: SessionDep) -> UserResponse:
    user.name = data.name.strip()
    await session.commit()
    return user_response(user)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: ChangePasswordRequest, principal: PrincipalDep, session: SessionDep
) -> Response:
    user = principal.user
    if user.password_hash and not verify_password(data.current_password or "", user.password_hash):
        raise HTTPException(status_code=403, detail="The current password is wrong.")
    user.password_hash = hash_password(data.new_password)
    await session.commit()
    # Sign out everywhere else, in case the old password was compromised.
    await user_repo.end_other_sessions(session, user.id, principal.session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    data: DeleteAccountRequest, request: Request, user: UserDep, services: ServicesDep, session: SessionDep
) -> Response:
    if data.confirm_email.strip().lower() != user.email:
        raise HTTPException(status_code=422, detail="Type your account's email address to confirm.")
    if user.password_hash and not verify_password(data.password or "", user.password_hash):
        raise HTTPException(status_code=403, detail="The password is wrong.")
    await user_repo.delete_user(session, user)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    if request.cookies.get(SESSION_COOKIE):
        response.delete_cookie(
            SESSION_COOKIE, path="/api", secure=services.settings.cookie_secure, httponly=True
        )
    return response


@router.get("/usage", response_model=UsageResponse)
async def usage(user: UserDep, services: ServicesDep, session: SessionDep) -> UsageResponse:
    settings = services.settings
    return UsageResponse(
        scrapes_today=await user_repo.scrapes_since(session, user.id, utcnow() - timedelta(days=1)),
        daily_scrape_quota=settings.daily_scrape_quota,
        monitors=await user_repo.count_owned(session, Monitor, user.id),
        max_monitors=settings.max_monitors,
        recipes=await user_repo.count_owned(session, Recipe, user.id),
        max_recipes=settings.max_recipes_per_user,
    )


@router.get("/api-keys", response_model=ApiKeyListResponse)
async def list_api_keys(user: UserDep, session: SessionDep) -> ApiKeyListResponse:
    return ApiKeyListResponse(
        items=[_key_response(key) for key in await user_repo.list_api_keys(session, user.id)]
    )


@router.post("/api-keys", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    data: ApiKeyCreateRequest, principal: PrincipalDep, session: SessionDep
) -> ApiKeyCreatedResponse:
    if principal.via != "session":
        # A leaked key shouldn't be able to mint more keys.
        raise HTTPException(status_code=403, detail="API keys can only be created from a signed-in browser.")
    try:
        key, raw = await user_repo.create_api_key(session, principal.user.id, data.name)
    except ValueError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return ApiKeyCreatedResponse(**_key_response(key).model_dump(), key=raw)


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(key_id: str, user: UserDep, session: SessionDep) -> Response:
    if not await user_repo.revoke_api_key(session, user.id, key_id):
        raise HTTPException(status_code=404, detail="API key was not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
