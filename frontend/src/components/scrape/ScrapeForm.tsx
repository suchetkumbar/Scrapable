import { ChevronDown, Loader2 } from "lucide-react";
import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { Switch } from "@/components/ui/switch";
import { LIMITS, useScrapeOptions, type ScrapeOptions } from "@/hooks/use-scrape-options";
import type { Recipe } from "@/lib/api/types";
import { recipeForUrl } from "@/lib/recipes";
import type { PaginationMode } from "@/lib/scrape";
import { normaliseUrl } from "@/lib/url";
import { cn } from "@/lib/utils";

const MODES: Array<{ value: PaginationMode; label: string; hint: string }> = [
  { value: "current", label: "This page", hint: "Scrape only the address you entered" },
  { value: "next", label: "Plus next page", hint: "Also follow one 'next page' link" },
  { value: "all", label: "Follow pages", hint: "Keep following pagination up to your limit" },
];

interface ScrapeFormProps {
  initialUrl?: string;
  busy?: boolean;
  error?: string | null;
  recipes?: Recipe[];
  recipeId?: string;
  onRecipeChange?: (recipeId: string) => void;
  onSubmit: (url: string, options: ScrapeOptions) => void;
}

export function ScrapeForm({
  initialUrl = "",
  busy = false,
  error,
  recipes = [],
  recipeId = "",
  onRecipeChange,
  onSubmit,
}: ScrapeFormProps) {
  const { options, update, reset } = useScrapeOptions();
  const [url, setUrl] = useState(initialUrl);
  const [invalid, setInvalid] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const ids = { input: useId(), help: useId(), error: useId(), advanced: useId(), recipe: useId() };
  const normalised = normaliseUrl(url);
  const suggestion = !recipeId && normalised ? recipeForUrl(recipes, normalised) : undefined;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setInvalid(!normalised);
    if (normalised) onSubmit(normalised, options);
  };

  const message = invalid ? "Enter a full web address, such as https://example.com." : error;

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <div>
        <label htmlFor={ids.input} className="sr-only">
          Page address
        </label>
        <div
          className={cn(
            "flex items-center gap-2 rounded-lg border-2 bg-card p-1.5 pl-4 transition-colors focus-within:border-primary",
            message ? "border-destructive" : "border-foreground"
          )}
        >
          <input
            id={ids.input}
            name="url"
            type="text"
            inputMode="url"
            autoComplete="url"
            spellCheck={false}
            autoFocus
            placeholder="https://quotes.toscrape.com/"
            value={url}
            onChange={(event) => {
              setUrl(event.target.value);
              if (invalid) setInvalid(false);
            }}
            aria-invalid={Boolean(message)}
            aria-describedby={message ? ids.error : ids.help}
            className="min-w-0 flex-1 bg-transparent py-2 font-mono text-base outline-none placeholder:text-muted-foreground/70 sm:text-lg"
          />
          <Button type="submit" size="lg" disabled={busy || !url.trim()}>
            {busy && <Loader2 className="animate-spin" aria-hidden="true" />}
            {busy ? "Starting" : "Scrape"}
          </Button>
        </div>
        {message ? (
          <p id={ids.error} role="alert" className="mt-2 text-sm text-destructive">
            {message}
          </p>
        ) : (
          <p id={ids.help} className="mt-2 text-sm text-muted-foreground">
            Any public page. Bare domains work too.
          </p>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <Segmented
          label="Pages to scrape"
          value={options.paginationMode}
          onChange={(paginationMode) => update({ paginationMode })}
          options={MODES}
          disabled={busy}
        />

        {options.paginationMode === "all" && (
          <NumberField
            label="Up to"
            suffix="pages"
            value={options.pageLimit}
            limits={LIMITS.pageLimit}
            onChange={(pageLimit) => update({ pageLimit })}
          />
        )}

        <label className="flex items-center gap-2.5 text-sm">
          <Switch
            checked={options.enableInfiniteScroll}
            onCheckedChange={(enableInfiniteScroll) => update({ enableInfiniteScroll })}
            disabled={busy}
          />
          Load infinite scroll
        </label>

        <button
          type="button"
          onClick={() => setShowAdvanced((open) => !open)}
          aria-expanded={showAdvanced}
          aria-controls={ids.advanced}
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          More options
          <ChevronDown className={cn("size-4 transition-transform", showAdvanced && "rotate-180")} aria-hidden="true" />
        </button>
      </div>

      {onRecipeChange && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm">
          <label htmlFor={ids.recipe}>Extract with</label>
          <select
            id={ids.recipe}
            value={recipeId}
            disabled={busy}
            onChange={(event) => onRecipeChange(event.target.value)}
            className="h-9 rounded-md border border-input bg-card px-2"
          >
            <option value="">Automatic detection</option>
            {recipes.map((recipe) => (
              <option key={recipe.id} value={recipe.id}>
                Recipe: {recipe.name}
              </option>
            ))}
          </select>
          {suggestion && (
            <button
              type="button"
              onClick={() => onRecipeChange(suggestion.id)}
              className="rounded-md bg-mark px-2 py-1 text-mark-foreground hover:bg-mark/80"
            >
              Use your "{suggestion.name}" recipe for this site
            </button>
          )}
        </div>
      )}

      {showAdvanced && (
        <fieldset id={ids.advanced} className="flex flex-wrap items-end gap-x-8 gap-y-4 rounded-lg bg-surface p-4">
          <legend className="sr-only">More options</legend>
          <NumberField
            label="Give up after"
            suffix="seconds"
            value={Math.round(options.timeoutMs / 1000)}
            limits={[LIMITS.timeoutMs[0] / 1000, LIMITS.timeoutMs[1] / 1000]}
            onChange={(seconds) => update({ timeoutMs: seconds * 1000 })}
          />
          <NumberField
            label="Wait after load"
            suffix="ms"
            step={100}
            value={options.renderDelayMs}
            limits={LIMITS.renderDelayMs}
            onChange={(renderDelayMs) => update({ renderDelayMs })}
          />
          <NumberField
            label="Keep up to"
            suffix="items per list"
            value={options.maxItems}
            limits={LIMITS.maxItems}
            onChange={(maxItems) => update({ maxItems })}
          />
          <button type="button" onClick={reset} className="text-sm text-primary underline-offset-4 hover:underline">
            Restore defaults
          </button>
        </fieldset>
      )}
    </form>
  );
}

interface NumberFieldProps {
  label: string;
  suffix: string;
  value: number;
  limits: readonly [number, number];
  step?: number;
  onChange: (value: number) => void;
}

function NumberField({ label, suffix, value, limits, step = 1, onChange }: NumberFieldProps) {
  const id = useId();
  const [min, max] = limits;
  return (
    <label htmlFor={id} className="flex items-center gap-2 text-sm">
      {label}
      <input
        id={id}
        type="number"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => {
          const next = Number(event.target.value);
          if (Number.isFinite(next)) onChange(Math.min(max, Math.max(min, next)));
        }}
        className="num h-8 w-20 rounded-md border border-input bg-card px-2 text-right"
      />
      <span className="text-muted-foreground">{suffix}</span>
    </label>
  );
}
