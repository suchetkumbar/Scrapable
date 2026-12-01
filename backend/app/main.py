import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.router import api_router
from backend.app.core.config import Settings, get_settings
from backend.app.services.runtime import AppServices, build_services

logger = logging.getLogger("backend.app")


def create_app(settings: Settings | None = None, services: AppServices | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app_services = services or build_services(settings)
        if settings.allow_private_networks:
            logger.warning("SCRAPABLE_ALLOW_PRIVATE_NETWORKS is enabled; do not use this in production.")
        await app_services.start()
        app.state.services = app_services
        try:
            yield
        finally:
            await app_services.shutdown()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Render, classify and paginate web pages with a headless browser, extract structured data, "
            "and monitor pages for changes.\n\n"
            "**Authentication:** send an API key as `Authorization: Bearer sk_scr_...` "
            "(create one under Account > API keys). The web app uses a session cookie instead."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred."})

    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "status": "ok",
            "health": f"{settings.api_prefix}/system/health",
            "docs": "/docs",
        }

    return app


app = create_app()
