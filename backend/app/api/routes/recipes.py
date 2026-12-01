from fastapi import APIRouter, HTTPException, Response, status

from backend.app.api.deps import SessionDep
from backend.app.repositories import recipes as recipe_repo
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
async def list_recipes(session: SessionDep) -> RecipeListResponse:
    recipes = await recipe_repo.list_recipes(session)
    return RecipeListResponse(items=[recipe_repo.to_response(recipe) for recipe in recipes])


@router.get("/templates", response_model=RecipeTemplateListResponse)
async def list_templates() -> RecipeTemplateListResponse:
    return RecipeTemplateListResponse(items=list(TEMPLATES))


@router.post("", response_model=RecipeResponse, status_code=status.HTTP_201_CREATED)
async def create_recipe(data: RecipeInput, session: SessionDep) -> RecipeResponse:
    return recipe_repo.to_response(await recipe_repo.create_recipe(session, data))


@router.get("/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(recipe_id: str, session: SessionDep) -> RecipeResponse:
    recipe = await recipe_repo.get_recipe(session, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    return recipe_repo.to_response(recipe)


@router.put("/{recipe_id}", response_model=RecipeResponse)
async def update_recipe(recipe_id: str, data: RecipeInput, session: SessionDep) -> RecipeResponse:
    recipe = await recipe_repo.get_recipe(session, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    return recipe_repo.to_response(await recipe_repo.update_recipe(session, recipe, data))


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(recipe_id: str, session: SessionDep) -> Response:
    recipe = await recipe_repo.get_recipe(session, recipe_id)
    if recipe is None:
        raise HTTPException(status_code=404, detail=RECIPE_NOT_FOUND)
    await recipe_repo.delete_recipe(session, recipe)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
