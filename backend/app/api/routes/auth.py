"""Sign up, sign in and out, and the optional "Sign in with GitHub" flow."""

from __future__ import annotations

import hmac
import logging
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from backend.app.api.deps import OptionalPrincipalDep, PrincipalDep, ServicesDep, SessionDep, get_client_ip
from backend.app.core.config import Settings
from backend.app.db.models import User
from backend.app.repositories import users as user_repo
from backend.app.schemas.auth import AuthProviders, LoginRequest, MeResponse, RegisterRequest, UserResponse
from backend.app.services.auth import SESSION_COOKIE, dummy_verify, new_session_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

OAUTH_STATE_COOKIE = "scrapable_oauth_state"
GITHUB_AUTHORIZE = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN = "https://github.com/login/oauth/access_token"  # noqa: S105 (a URL, not a secret)
GITHUB_API = "https://api.github.com"
BAD_CREDENTIALS = "That email and password don't match an account."


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        has_password=bool(user.password_hash),
        github_linked=bool(user.github_id),
        created_at=user.created_at,
    )


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api",
    )


def github_enabled(settings: Settings) -> bool:
    return bool(settings.github_client_id and settings.github_client_secret)


@router.get("/providers", response_model=AuthProviders)
async def providers(services: ServicesDep) -> AuthProviders:
    return AuthProviders(
        registration=services.settings.allow_registration, github=github_enabled(services.settings)
    )


@router.post("/register", response_model=MeResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest, request: Request, response: Response, services: ServicesDep, session: SessionDep
) -> MeResponse:
    if not services.settings.allow_registration:
        raise HTTPException(status_code=403, detail="New accounts are turned off on this server.")
    _throttle(services, request, data.email)
    try:
        user = await user_repo.create_user(session, email=data.email, password=data.password, name=data.name)
    except user_repo.EmailTakenError as exc:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists. Sign in instead."
        ) from exc
    token = await user_repo.start_session(
        session, user, days=services.settings.session_days, user_agent=request.headers.get("user-agent", "")
    )
    set_session_cookie(response, token, services.settings)
    return MeResponse(user=user_response(user), auth="session")


@router.post("/login", response_model=MeResponse)
async def login(
    data: LoginRequest, request: Request, response: Response, services: ServicesDep, session: SessionDep
) -> MeResponse:
    _throttle(services, request, data.email)
    user = await user_repo.find_by_email(session, data.email)
    if user is None:
        dummy_verify()
        raise HTTPException(status_code=401, detail=BAD_CREDENTIALS)
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail=BAD_CREDENTIALS)
    token = await user_repo.start_session(
        session, user, days=services.settings.session_days, user_agent=request.headers.get("user-agent", "")
    )
    set_session_cookie(response, token, services.settings)
    return MeResponse(user=user_response(user), auth="session")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request, principal: OptionalPrincipalDep, services: ServicesDep, session: SessionDep
) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token and principal is not None:
        await user_repo.end_session(session, token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE, path="/api", secure=services.settings.cookie_secure, httponly=True)
    return response


@router.get("/me", response_model=MeResponse)
async def me(principal: PrincipalDep) -> MeResponse:
    return MeResponse(user=user_response(principal.user), auth=principal.via)


def _throttle(services: ServicesDep, request: Request, email: str) -> None:
    ip = get_client_ip(request)
    for key in (f"{ip}|{email.lower()}", ip):
        limit = services.login_rate_limiter if "|" in key else services.login_ip_rate_limiter
        if limit.hit(key) is not None:
            raise HTTPException(
                status_code=429,
                detail="Too many attempts. Wait a few minutes and try again.",
                headers={"Retry-After": "900"},
            )


# GitHub -----------------------------------------------------------------------------


def _safe_next(value: str | None) -> str:
    """Only same-site paths, so the sign-in flow can't be used as an open redirect."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/"


@router.get("/github/start", include_in_schema=False)
async def github_start(
    services: ServicesDep, next: Annotated[str | None, Query()] = None
) -> RedirectResponse:
    settings = services.settings
    if not github_enabled(settings):
        raise HTTPException(status_code=404, detail="GitHub sign-in isn't set up on this server.")
    state = new_session_token()
    query = urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": f"{settings.public_url.rstrip('/')}/api/auth/github/callback",
            "scope": "read:user user:email",
            "state": state,
            "allow_signup": "true",
        }
    )
    response = RedirectResponse(f"{GITHUB_AUTHORIZE}?{query}", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        f"{state}|{_safe_next(next)}",
        max_age=600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/auth/github",
    )
    return response


@router.get("/github/callback", include_in_schema=False)
async def github_callback(
    request: Request,
    services: ServicesDep,
    session: SessionDep,
    code: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
) -> RedirectResponse:
    settings = services.settings
    app = settings.public_url.rstrip("/")
    stored = request.cookies.get(OAUTH_STATE_COOKIE, "")
    expected_state, _, next_path = stored.partition("|")

    def fail(reason: str) -> RedirectResponse:
        response = RedirectResponse(f"{app}/login?error={reason}", status_code=status.HTTP_302_FOUND)
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth/github")
        return response

    if not github_enabled(settings):
        return fail("github-disabled")
    if not code or not state or not expected_state or not hmac.compare_digest(state, expected_state):
        return fail("github-state")

    try:
        profile, email = await _github_identity(services.http, settings, code)
    except (httpx.HTTPError, KeyError, ValueError):
        logger.warning("GitHub sign-in failed", exc_info=True)
        return fail("github")
    if email is None:
        return fail("github-email")

    github_id = str(profile["id"])
    user = await user_repo.find_by_github(session, github_id)
    if user is None:
        user = await user_repo.find_by_email(session, email)
        if user is not None:
            # GitHub verified this address, so it is safe to link it to the existing account.
            user.github_id = github_id
            await session.commit()
        elif settings.allow_registration:
            user = await user_repo.create_user(
                session,
                email=email,
                password=None,
                name=str(profile.get("name") or profile.get("login") or ""),
                github_id=github_id,
            )
        else:
            return fail("registration-closed")

    token = await user_repo.start_session(
        session, user, days=settings.session_days, user_agent=request.headers.get("user-agent", "")
    )
    response = RedirectResponse(f"{app}{_safe_next(next_path)}", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth/github")
    set_session_cookie(response, token, settings)
    return response


async def _github_identity(http: httpx.AsyncClient, settings: Settings, code: str) -> tuple[dict, str | None]:
    assert settings.github_client_secret is not None
    token_response = await http.post(
        GITHUB_TOKEN,
        data={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret.get_secret_value(),
            "code": code,
        },
        headers={"Accept": "application/json"},
    )
    token_response.raise_for_status()
    access_token = token_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"}

    profile_response = await http.get(f"{GITHUB_API}/user", headers=headers)
    profile_response.raise_for_status()
    emails_response = await http.get(f"{GITHUB_API}/user/emails", headers=headers)
    emails_response.raise_for_status()

    verified = [entry for entry in emails_response.json() if entry.get("verified")]
    primary = next((entry for entry in verified if entry.get("primary")), verified[0] if verified else None)
    return profile_response.json(), (str(primary["email"]).lower() if primary else None)
