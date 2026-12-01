import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import type { Recipe, RecipeTemplate } from "@/lib/api/types";
import type { RecipeDraftState } from "@/lib/datasets";
import { formatDateTime, plural, timeAgo } from "@/lib/format";
import { deleteRecipe, listRecipes, listTemplates } from "@/lib/recipes";

export default function RecipesPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const recipes = useQuery({ queryKey: ["recipes"], queryFn: listRecipes });
  const templates = useQuery({ queryKey: ["recipe-templates"], queryFn: listTemplates, staleTime: Infinity });

  const remove = useMutation({
    mutationFn: (recipe: Recipe) => deleteRecipe(recipe.id),
    onSuccess: (_, recipe) => {
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      toast.success(`Deleted ${recipe.name}`);
    },
    onError: (error) => toast.error("Couldn't delete the recipe", { description: error.message }),
  });

  const startFrom = (template: RecipeTemplate) =>
    navigate("/recipes/new", {
      state: {
        draft: {
          name: template.name,
          description: template.description,
          site: null,
          itemSelector: template.itemSelector,
          fields: template.fields,
        },
      } satisfies RecipeDraftState,
    });

  return (
    <section className="pt-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">Recipes</h1>
          <p className="mt-2 max-w-prose text-muted-foreground">
            A recipe tells Scrapable which elements on a page are items, and which values to read from each one.
            Save one for a site you scrape often and every result comes back as the same table.
          </p>
        </div>
        <Link to="/recipes/new" className={buttonClasses("primary")}>
          <Plus aria-hidden="true" />
          New recipe
        </Link>
      </div>

      <div className="mt-8">
        {recipes.isError && (
          <p role="alert" className="text-destructive">
            Couldn't load recipes: {recipes.error.message}
          </p>
        )}
        {recipes.data && recipes.data.length > 0 && (
          <ul className="divide-y rounded-lg border bg-card">
            {recipes.data.map((recipe) => (
              <li key={recipe.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3.5">
                <div className="min-w-0 flex-1">
                  <Link to={`/recipes/${recipe.id}`} className="font-semibold hover:underline">
                    {recipe.name}
                  </Link>
                  <p className="mt-0.5 text-sm text-muted-foreground">
                    {recipe.site && <span className="font-mono text-xs">{recipe.site}</span>}
                    {recipe.site && ", "}
                    {plural(recipe.fields.length, "field")}, edited{" "}
                    <time dateTime={recipe.updatedAt} title={formatDateTime(recipe.updatedAt)}>
                      {timeAgo(recipe.updatedAt)}
                    </time>
                  </p>
                </div>
                <Link to={`/?recipe=${encodeURIComponent(recipe.id)}`} className={buttonClasses("secondary", "sm")}>
                  Scrape with it
                </Link>
                <ConfirmDialog
                  title={`Delete ${recipe.name}?`}
                  description="Results already scraped with it keep their data."
                  confirmLabel="Delete recipe"
                  onConfirm={() => remove.mutate(recipe)}
                  trigger={
                    <Button variant="ghost" size="sm" aria-label={`Delete ${recipe.name}`} className="text-muted-foreground hover:text-destructive">
                      <Trash2 aria-hidden="true" />
                    </Button>
                  }
                />
              </li>
            ))}
          </ul>
        )}
        {recipes.data?.length === 0 && (
          <div className="rounded-lg bg-surface p-5">
            <p className="font-medium">No recipes yet.</p>
            <p className="mt-1 text-sm text-muted-foreground">
              The quickest start: open any result, go to its Data tab and choose Save as recipe. Or start from a
              template below.
            </p>
          </div>
        )}
      </div>

      <section aria-labelledby="templates-heading" className="mt-14">
        <h2 id="templates-heading" className="text-lg font-bold tracking-tight">
          Start from a template
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">General patterns that work on many sites. Test and adjust before saving.</p>
        <ul className="mt-4 grid gap-3 sm:grid-cols-2">
          {templates.data?.map((template) => (
            <li key={template.key} className="flex flex-col rounded-lg border bg-card p-4">
              <p className="font-semibold">{template.name}</p>
              <p className="mt-1 flex-1 text-sm text-muted-foreground">{template.description}</p>
              <p className="mt-3 truncate font-mono text-xs text-muted-foreground" title={template.itemSelector}>
                {template.itemSelector}
              </p>
              <Button variant="secondary" size="sm" className="mt-3 self-start" onClick={() => startFrom(template)}>
                Use this template
              </Button>
            </li>
          ))}
        </ul>
      </section>
    </section>
  );
}
