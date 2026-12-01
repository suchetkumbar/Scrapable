from fastapi import APIRouter

from backend.app.api.routes.account import router as account_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.monitors import router as monitors_router
from backend.app.api.routes.recipes import router as recipes_router
from backend.app.api.routes.results import router as results_router
from backend.app.api.routes.scrape import router as scrape_router
from backend.app.api.routes.system import router as system_router

api_router = APIRouter()
api_router.include_router(system_router)
api_router.include_router(auth_router)
api_router.include_router(account_router)
api_router.include_router(scrape_router)
api_router.include_router(results_router)
api_router.include_router(recipes_router)
api_router.include_router(monitors_router)
