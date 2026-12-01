import { apiRequest } from "@/lib/api/client";
import type { Recipe, RecipeInput, RecipeTemplate } from "@/lib/api/types";

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
const recipePath = (id: string) => `/recipes/${encodeURIComponent(id)}`;

export const listRecipes = () => apiRequest<{ items: Recipe[] }>("/recipes").then((data) => data.items);
export const listTemplates = () =>
  apiRequest<{ items: RecipeTemplate[] }>("/recipes/templates").then((data) => data.items);
export const getRecipe = (id: string) => apiRequest<Recipe>(recipePath(id));
export const createRecipe = (input: RecipeInput) => apiRequest<Recipe>("/recipes", json("POST", input));
export const updateRecipe = (id: string, input: RecipeInput) => apiRequest<Recipe>(recipePath(id), json("PUT", input));
export const deleteRecipe = (id: string) => apiRequest<void>(recipePath(id), { method: "DELETE" });

/** The saved recipe made for this page's site, if any. */
export function recipeForUrl(recipes: Recipe[], url: string): Recipe | undefined {
  let host: string;
  try {
    host = new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return undefined;
  }
  return recipes.find((recipe) => recipe.site && (host === recipe.site || host.endsWith(`.${recipe.site}`)));
}
