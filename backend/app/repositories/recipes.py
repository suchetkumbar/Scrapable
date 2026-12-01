"""Database access for saved recipes."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import Recipe
from backend.app.schemas.datasets import RecipeField, RecipeSpec
from backend.app.schemas.recipes import RecipeInput, RecipeResponse

MAX_RECIPES = 500


async def list_recipes(session: AsyncSession, *, owner_id: str) -> list[Recipe]:
    stmt = (
        select(Recipe)
        .where(Recipe.owner_id == owner_id)
        .order_by(Recipe.updated_at.desc(), Recipe.id)
        .limit(MAX_RECIPES)
    )
    return list((await session.scalars(stmt)).all())


async def get_recipe(session: AsyncSession, recipe_id: str, *, owner_id: str | None = None) -> Recipe | None:
    recipe = await session.get(Recipe, recipe_id)
    if recipe is not None and owner_id is not None and recipe.owner_id != owner_id:
        return None
    return recipe


async def create_recipe(session: AsyncSession, data: RecipeInput, *, owner_id: str | None = None) -> Recipe:
    recipe = Recipe(owner_id=owner_id, **_columns(data))
    session.add(recipe)
    await session.commit()
    return recipe


async def update_recipe(session: AsyncSession, recipe: Recipe, data: RecipeInput) -> Recipe:
    for key, value in _columns(data).items():
        setattr(recipe, key, value)
    await session.commit()
    await session.refresh(recipe)
    return recipe


async def delete_recipe(session: AsyncSession, recipe: Recipe) -> None:
    await session.delete(recipe)
    await session.commit()


def to_response(recipe: Recipe) -> RecipeResponse:
    return RecipeResponse(
        id=recipe.id,
        name=recipe.name,
        description=recipe.description,
        site=recipe.site,
        item_selector=recipe.item_selector,
        fields=[RecipeField.model_validate(field) for field in recipe.fields],
        created_at=recipe.created_at,
        updated_at=recipe.updated_at,
    )


def to_spec(recipe: Recipe) -> RecipeSpec:
    """Snapshot a saved recipe for a job, so later edits don't change past scrapes."""
    return RecipeSpec(
        name=recipe.name,
        item_selector=recipe.item_selector,
        fields=[RecipeField.model_validate(field) for field in recipe.fields],
    )


def _columns(data: RecipeInput) -> dict[str, object]:
    return {
        "name": data.name,
        "description": data.description,
        "site": data.site,
        "item_selector": data.item_selector,
        "fields": [field.model_dump(mode="json", by_alias=False) for field in data.fields],
    }
