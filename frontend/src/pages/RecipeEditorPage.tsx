import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Plus, Trash2, X } from "lucide-react";
import { useEffect, useId, useState, type FormEvent, type ReactNode } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { DatasetTable } from "@/components/data/DatasetTable";
import { ProgressSweep } from "@/components/scrape/ProgressSweep";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { useRecipeTest } from "@/hooks/use-recipe-test";
import { ApiError } from "@/lib/api/client";
import type { RecipeField, RecipeInput } from "@/lib/api/types";
import type { RecipeDraftState } from "@/lib/datasets";
import { plural } from "@/lib/format";
import { createRecipe, deleteRecipe, getRecipe, updateRecipe } from "@/lib/recipes";
import { normaliseUrl } from "@/lib/url";
import { cn } from "@/lib/utils";
import { EmptyPage } from "@/pages/NotFound";

const BLANK: RecipeInput = {
  name: "",
  description: "",
  site: "",
  itemSelector: "",
  fields: [{ name: "", selector: "", attribute: "text", multiple: false }],
};

const inputClass =
  "h-10 w-full rounded-md border border-input bg-card px-3 text-sm placeholder:text-muted-foreground aria-[invalid=true]:border-destructive";

export default function RecipeEditorPage() {
  const { recipeId } = useParams();
  const location = useLocation();
  const draftState = location.state as RecipeDraftState | null;

  const existing = useQuery({
    queryKey: ["recipe", recipeId],
    queryFn: () => getRecipe(recipeId ?? ""),
    enabled: Boolean(recipeId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
  });

  if (recipeId && existing.isPending) return <p className="pt-16 text-muted-foreground">Loading recipe...</p>;
  if (recipeId && existing.isError) {
    return existing.error instanceof ApiError && existing.error.status === 404 ? (
      <EmptyPage title="This recipe doesn't exist" body="It may have been deleted." />
    ) : (
      <EmptyPage title="Couldn't load this recipe" body={existing.error.message} />
    );
  }

  const initial: RecipeInput = existing.data
    ? {
        name: existing.data.name,
        description: existing.data.description ?? "",
        site: existing.data.site ?? "",
        itemSelector: existing.data.itemSelector,
        fields: existing.data.fields,
      }
    : (draftState?.draft ?? BLANK);

  const testUrl = draftState?.testUrl ?? (initial.site ? `https://${initial.site}/` : "");

  return <Editor key={recipeId ?? "new"} recipeId={recipeId} initial={initial} initialTestUrl={testUrl} />;
}

function Editor({ recipeId, initial, initialTestUrl }: { recipeId?: string; initial: RecipeInput; initialTestUrl: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [recipe, setRecipe] = useState<RecipeInput>(initial);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [testUrl, setTestUrl] = useState(initialTestUrl);
  const [testUrlInvalid, setTestUrlInvalid] = useState(false);
  const test = useRecipeTest();
  const ids = { name: useId(), site: useId(), description: useId(), items: useId(), testUrl: useId() };

  const fields = recipe.fields;
  const setFields = (next: RecipeField[]) => setRecipe((current) => ({ ...current, fields: next }));
  const updateField = (index: number, patch: Partial<RecipeField>) =>
    setFields(fields.map((field, i) => (i === index ? { ...field, ...patch } : field)));

  const payload = (): RecipeInput => ({
    ...recipe,
    site: recipe.site?.trim() ? recipe.site.trim() : null,
    fields: fields.filter((field) => field.name.trim()),
  });

  const save = useMutation({
    mutationFn: () => (recipeId ? updateRecipe(recipeId, payload()) : createRecipe(payload())),
    onSuccess: (saved) => {
      setSaveError(null);
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      queryClient.setQueryData(["recipe", saved.id], saved);
      toast.success(recipeId ? "Recipe saved" : "Recipe created");
      if (!recipeId) navigate(`/recipes/${saved.id}`, { replace: true });
    },
    onError: (error) => setSaveError(error.message),
  });

  const remove = useMutation({
    mutationFn: () => deleteRecipe(recipeId ?? ""),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      toast.success("Recipe deleted");
      navigate("/recipes");
    },
    onError: (error) => toast.error("Couldn't delete the recipe", { description: error.message }),
  });

  // Keep the test URL useful if the site is filled in after opening the page.
  useEffect(() => {
    if (!testUrl && recipe.site?.trim()) setTestUrl(`https://${recipe.site.trim()}/`);
  }, [recipe.site, testUrl]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };

  const runTest = () => {
    const url = normaliseUrl(testUrl);
    setTestUrlInvalid(!url);
    if (url) void test.run(url, { name: recipe.name, itemSelector: recipe.itemSelector, fields: payload().fields });
  };

  const canTest = Boolean(recipe.itemSelector.trim() && fields.some((field) => field.name.trim()));

  return (
    <form onSubmit={submit} className="pt-12" noValidate>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-muted-foreground">{recipeId ? "Edit recipe" : "New recipe"}</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight">{recipe.name.trim() || "Untitled recipe"}</h1>
        </div>
        <div className="flex gap-2">
          {recipeId && (
            <ConfirmDialog
              title="Delete this recipe?"
              description="Results already scraped with it keep their data."
              confirmLabel="Delete recipe"
              onConfirm={() => remove.mutate()}
              trigger={
                <Button variant="ghost" className="text-muted-foreground hover:text-destructive">
                  <Trash2 aria-hidden="true" />
                  Delete
                </Button>
              }
            />
          )}
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving" : recipeId ? "Save changes" : "Save recipe"}
          </Button>
        </div>
      </div>

      {saveError && (
        <p role="alert" className="mt-6 rounded-lg border-l-4 border-destructive bg-card px-4 py-3 text-sm">
          {saveError}
        </p>
      )}

      <div className="mt-8 grid gap-5 md:grid-cols-2">
        <Field label="Name" htmlFor={ids.name}>
          <input
            id={ids.name}
            className={inputClass}
            value={recipe.name}
            maxLength={120}
            placeholder="Book listings"
            onChange={(event) => setRecipe({ ...recipe, name: event.target.value })}
          />
        </Field>
        <Field label="Site" htmlFor={ids.site} hint="Optional. Suggested when you scrape this site.">
          <input
            id={ids.site}
            className={cn(inputClass, "font-mono")}
            value={recipe.site ?? ""}
            placeholder="books.toscrape.com"
            spellCheck={false}
            onChange={(event) => setRecipe({ ...recipe, site: event.target.value })}
          />
        </Field>
        <Field label="Description" htmlFor={ids.description} className="md:col-span-2">
          <input
            id={ids.description}
            className={inputClass}
            value={recipe.description ?? ""}
            maxLength={500}
            placeholder="What this recipe collects"
            onChange={(event) => setRecipe({ ...recipe, description: event.target.value })}
          />
        </Field>
      </div>

      <section aria-labelledby="items-heading" className="mt-10">
        <h2 id="items-heading" className="text-lg font-bold tracking-tight">
          Items
        </h2>
        <Field
          label="Item selector"
          htmlFor={ids.items}
          hint="A CSS selector that matches each item: one row per match. For example div.quote or table tbody tr."
          className="mt-3 max-w-2xl"
        >
          <input
            id={ids.items}
            className={cn(inputClass, "font-mono")}
            value={recipe.itemSelector}
            spellCheck={false}
            placeholder="article.product_pod"
            onChange={(event) => setRecipe({ ...recipe, itemSelector: event.target.value })}
          />
        </Field>
      </section>

      <section aria-labelledby="fields-heading" className="mt-10">
        <h2 id="fields-heading" className="text-lg font-bold tracking-tight">
          Fields
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Each field becomes a column. Selectors are relative to the item; leave one empty to read the item itself.
        </p>
        <div className="mt-4 overflow-x-auto rounded-lg border bg-card">
          <table className="w-full min-w-[44rem] text-sm">
            <thead className="border-b text-left text-muted-foreground">
              <tr>
                <th scope="col" className="px-3 py-2 font-medium">
                  Name
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  Selector
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  Value to read
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  All matches
                </th>
                <th scope="col">
                  <span className="sr-only">Remove</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {fields.map((field, index) => (
                <FieldRow
                  key={index}
                  index={index}
                  field={field}
                  onChange={(patch) => updateField(index, patch)}
                  onRemove={fields.length > 1 ? () => setFields(fields.filter((_, i) => i !== index)) : undefined}
                />
              ))}
            </tbody>
          </table>
        </div>
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          disabled={fields.length >= 30}
          onClick={() => setFields([...fields, { name: "", selector: "", attribute: "text", multiple: false }])}
        >
          <Plus aria-hidden="true" />
          Add field
        </Button>
      </section>

      <section aria-labelledby="test-heading" className="mt-12 rounded-lg bg-surface p-5">
        <h2 id="test-heading" className="text-lg font-bold tracking-tight">
          Test on a page
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Runs the recipe on one page without saving anything to your history.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <label htmlFor={ids.testUrl} className="sr-only">
            Page to test on
          </label>
          <input
            id={ids.testUrl}
            className={cn(inputClass, "max-w-xl flex-1 font-mono")}
            value={testUrl}
            placeholder="https://books.toscrape.com/"
            spellCheck={false}
            aria-invalid={testUrlInvalid}
            onChange={(event) => setTestUrl(event.target.value)}
          />
          <Button variant="secondary" onClick={runTest} disabled={!canTest || test.running}>
            <FlaskConical aria-hidden="true" />
            {test.running ? "Testing" : "Test recipe"}
          </Button>
        </div>
        {testUrlInvalid && (
          <p role="alert" className="mt-2 text-sm text-destructive">
            Enter a full web address to test on.
          </p>
        )}

        {test.running && <ProgressSweep status={test.status} className="mt-6 max-w-xl" />}
        {test.error && (
          <p role="alert" className="mt-4 text-sm text-destructive">
            {test.error}
          </p>
        )}
        {test.dataset && !test.running && (
          <div className="mt-6">
            <p className="text-sm font-medium" aria-live="polite">
              {test.dataset.totalRows
                ? `Matched ${plural(test.dataset.totalRows, "item")}.`
                : "The item selector didn't match anything on this page."}
            </p>
            {(test.dataset.errors ?? []).length > 0 && (
              <ul role="alert" className="mt-2 space-y-1 text-sm text-destructive">
                {(test.dataset.errors ?? []).map((error) => (
                  <li key={error}>{error}</li>
                ))}
              </ul>
            )}
            {test.dataset.rows.length > 0 && (
              <div className="mt-3">
                <DatasetTable dataset={test.dataset} rows={test.dataset.rows} />
              </div>
            )}
          </div>
        )}
      </section>
    </form>
  );
}

function Field({
  label,
  htmlFor,
  hint,
  className,
  children,
}: {
  label: string;
  htmlFor: string;
  hint?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={className}>
      <label htmlFor={htmlFor} className="text-sm font-medium">
        {label}
      </label>
      <div className="mt-1.5">{children}</div>
      {hint && <p className="mt-1.5 text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

type ValueKind = "text" | "href" | "src" | "attribute";

const kindOf = (attribute: string): ValueKind =>
  attribute === "text" || attribute === "href" || attribute === "src" ? attribute : "attribute";

function FieldRow({
  index,
  field,
  onChange,
  onRemove,
}: {
  index: number;
  field: RecipeField;
  onChange: (patch: Partial<RecipeField>) => void;
  onRemove?: () => void;
}) {
  const kind = kindOf(field.attribute ?? "text");
  const label = field.name.trim() || `field ${index + 1}`;
  const cell = "h-9 w-full rounded-md border border-input bg-background px-2 text-sm";

  return (
    <tr className="align-top">
      <td className="px-3 py-2">
        <input
          aria-label={`Name of field ${index + 1}`}
          className={cell}
          value={field.name}
          maxLength={60}
          placeholder="Title"
          onChange={(event) => onChange({ name: event.target.value })}
        />
      </td>
      <td className="px-3 py-2">
        <input
          aria-label={`Selector for ${label}`}
          className={cn(cell, "font-mono")}
          value={field.selector ?? ""}
          spellCheck={false}
          placeholder="h3 a"
          onChange={(event) => onChange({ selector: event.target.value })}
        />
      </td>
      <td className="px-3 py-2">
        <div className="flex gap-2">
          <select
            aria-label={`Value to read for ${label}`}
            className={cn(cell, "w-auto")}
            value={kind}
            onChange={(event) => {
              const next = event.target.value as ValueKind;
              onChange({ attribute: next === "attribute" ? "data-id" : next });
            }}
          >
            <option value="text">Text</option>
            <option value="href">Link address</option>
            <option value="src">Image address</option>
            <option value="attribute">Attribute</option>
          </select>
          {kind === "attribute" && (
            <input
              aria-label={`Attribute name for ${label}`}
              className={cn(cell, "w-32 font-mono")}
              value={field.attribute}
              spellCheck={false}
              onChange={(event) => onChange({ attribute: event.target.value })}
            />
          )}
        </div>
      </td>
      <td className="px-3 py-2">
        <input
          type="checkbox"
          aria-label={`Keep all matches for ${label}`}
          className="mt-2.5 size-4 accent-[hsl(var(--primary))]"
          checked={Boolean(field.multiple)}
          onChange={(event) => onChange({ multiple: event.target.checked })}
        />
      </td>
      <td className="px-2 py-2">
        {onRemove && (
          <button
            type="button"
            aria-label={`Remove ${label}`}
            onClick={onRemove}
            className="mt-1 rounded-md p-1.5 text-muted-foreground hover:bg-surface hover:text-destructive"
          >
            <X className="size-4" />
          </button>
        )}
      </td>
    </tr>
  );
}
