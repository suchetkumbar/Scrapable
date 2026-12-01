from fastapi import APIRouter, HTTPException, Response, status

from backend.app.api.deps import ServicesDep, SessionDep, UserDep
from backend.app.db.models import Recipe
from backend.app.repositories import recipes as recipe_repo
from backend.app.repositories import users as user_repo
from backend.app.schemas.recipes import (
    RecipeInput,
    RecipeListResponse,
    RecipeResponse,
    RecipeTemplateListResponse,
)
from backend.app.services.recipe_templates import TEMPLATES

router = APIRouter(prefix="/recipes", tags=["recipes"])

RECIPE_NOT_FOUND = "Recipe was not found."


@router.get("", response_model=RecipeListResponse)
async def list_recipes(session: SessionDep, user: UserDep) -> RecipeListResponse:
    recipes = await recipe_repo.list_recipes(session, owner_id=user.id)
    return RecipeListResponse(items=[recipe_repo.to_response(recipe) for recipe in recipes])


@router.get("/templates", response_model=RecipeTemplateListResponse)
async def list_templates() -> RecipeTemplateListResponse:
    return RecipeTemplateListResponse(items=list(TEMPLATES))


@router.post("", response_model=RecipeResponse, status_code=status.HTTP_201_CREATED)
async def create_recipe(
    data: RecipeInput, session: SessionDep, user: UserDep, services: ServicesDep
) -> RecipeResponse:
    if await user_repo.count_owned(session, Recipe, user.id) >= services.settings.max_recipes_per_user:
        raise HTTPException(status_code=429, detail="You've reached the recipe limit for your account.")
    return recipe_repo.to_response(await recipe_repo.create_recipe(session, data, owner_id=user.id))


@router.get("/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(recipe_id: str, session: SessionDep, user: UserDep) -> RecipeResponse:
    recipe = await recipe_repo.get_recipe(session, recipe_id, owner_id=user.id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    return recipe_repo.to_response(recipe)


@router.put("/{recipe_id}", response_model=RecipeResponse)
async def update_recipe(
    recipe_id: str, data: RecipeInput, session: SessionDep, user: UserDep
) -> RecipeResponse:
    recipe = await recipe_repo.get_recipe(session, recipe_id, owner_id=user.id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    return recipe_repo.to_response(await recipe_repo.update_recipe(session, recipe, data))


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(recipe_id: str, session: SessionDep, user: UserDep) -> Response:
    recipe = await recipe_repo.get_recipe(session, recipe_id, owner_id=user.id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    await recipe_repo.delete_recipe(session, recipe)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
