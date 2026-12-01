import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { Switch } from "@/components/ui/switch";
import { useBackendHealth } from "@/hooks/use-backend-health";
import { ApiError } from "@/lib/api/client";
import type { Monitor, MonitorInput } from "@/lib/api/types";
import { hostname, intervalLabel } from "@/lib/format";
import { createMonitor, getMonitor, INTERVAL_PRESETS, toInput, updateMonitor } from "@/lib/monitors";
import { listRecipes } from "@/lib/recipes";
import type { PaginationMode } from "@/lib/scrape";
import { normaliseUrl } from "@/lib/url";
import { cn } from "@/lib/utils";
import { EmptyPage } from "@/pages/NotFound";

const inputClass =
  "h-10 w-full rounded-md border border-input bg-card px-3 text-sm placeholder:text-muted-foreground aria-[invalid=true]:border-destructive";

export default function MonitorFormPage() {
  const { monitorId } = useParams();
  const [params] = useSearchParams();
  const existing = useQuery({
    queryKey: ["monitor", monitorId],
    queryFn: () => getMonitor(monitorId ?? ""),
    enabled: Boolean(monitorId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
  });

  if (monitorId && existing.isPending) return <p className="pt-16 text-muted-foreground">Loading monitor...</p>;
  if (monitorId && existing.isError) {
    return <EmptyPage title="This monitor doesn't exist" body="It may have been deleted." />;
  }

  const fromUrl = params.get("url") ?? "";
  const initial: MonitorInput = existing.data
    ? toInput(existing.data)
    : {
        name: params.get("name") ?? (fromUrl ? `Changes on ${hostname(fromUrl)}` : ""),
        url: fromUrl,
        recipeId: params.get("recipe") || null,
        paginationMode: "current",
        pageLimit: 3,
        enableInfiniteScroll: true,
        intervalMinutes: 1440,
        enabled: true,
        keyField: null,
        notifyOn: "changes",
        webhookUrl: null,
        email: null,
      };

  return <MonitorForm key={monitorId ?? "new"} monitor={existing.data} initial={initial} />;
}

function MonitorForm({ monitor, initial }: { monitor?: Monitor; initial: MonitorInput }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const health = useBackendHealth();
  const recipes = useQuery({ queryKey: ["recipes"], queryFn: listRecipes });
  const [form, setForm] = useState<MonitorInput>(initial);
  const [error, setError] = useState<string | null>(null);
  const [urlInvalid, setUrlInvalid] = useState(false);
  const ids = { name: useId(), url: useId(), recipe: useId(), interval: useId(), key: useId(), webhook: useId(), email: useId() };
  const emailEnabled = health.data?.features?.emailNotifications ?? false;

  const set = (patch: Partial<MonitorInput>) => setForm((current) => ({ ...current, ...patch }));

  const save = useMutation({
    mutationFn: (input: MonitorInput) => (monitor ? updateMonitor(monitor.id, input) : createMonitor(input)),
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ["monitors"] });
      queryClient.setQueryData(["monitor", saved.id], saved);
      toast.success(monitor ? "Monitor saved" : "Monitor created");
      navigate(`/monitors/${saved.id}`, { replace: Boolean(monitor) });
    },
    onError: (caught) => setError(caught.message),
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const url = normaliseUrl(String(form.url));
    setUrlInvalid(!url);
    if (!url) return;
    setError(null);
    save.mutate({
      ...form,
      url,
      name: form.name.trim() || `Changes on ${hostname(url)}`,
      webhookUrl: form.webhookUrl?.trim() || null,
      email: form.email?.trim() || null,
      keyField: form.keyField?.trim() || null,
    });
  };

  const presets = INTERVAL_PRESETS.some((preset) => preset.minutes === form.intervalMinutes)
    ? INTERVAL_PRESETS
    : [...INTERVAL_PRESETS, { minutes: form.intervalMinutes, label: intervalLabel(form.intervalMinutes) }];

  return (
    <form onSubmit={submit} noValidate className="max-w-3xl pt-12">
      <p className="text-muted-foreground">{monitor ? "Edit monitor" : "New monitor"}</p>
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight">{form.name.trim() || "Untitled monitor"}</h1>

      {error && (
        <p role="alert" className="mt-6 rounded-lg border-l-4 border-destructive bg-card px-4 py-3 text-sm">
          {error}
        </p>
      )}

      <Section title="What to watch">
        <Field label="Page address" htmlFor={ids.url}>
          <input
            id={ids.url}
            className={cn(inputClass, "font-mono")}
            value={String(form.url)}
            placeholder="https://books.toscrape.com/"
            spellCheck={false}
            aria-invalid={urlInvalid}
            onChange={(event) => set({ url: event.target.value })}
          />
          {urlInvalid && (
            <p role="alert" className="mt-1.5 text-sm text-destructive">
              Enter a full web address, such as https://example.com.
            </p>
          )}
        </Field>
        <Field label="Name" htmlFor={ids.name}>
          <input
            id={ids.name}
            className={inputClass}
            value={form.name}
            maxLength={120}
            placeholder="Book prices"
            onChange={(event) => set({ name: event.target.value })}
          />
        </Field>
        <Field
          label="Extract with"
          htmlFor={ids.recipe}
          hint="A recipe gives the most reliable comparisons. Automatic detection tracks the main list on the page."
        >
          <select
            id={ids.recipe}
            className={inputClass}
            value={form.recipeId ?? ""}
            onChange={(event) => set({ recipeId: event.target.value || null })}
          >
            <option value="">Automatic detection</option>
            {recipes.data?.map((recipe) => (
              <option key={recipe.id} value={recipe.id}>
                Recipe: {recipe.name}
              </option>
            ))}
          </select>
        </Field>
        <div className="flex flex-wrap items-center gap-4">
          <Segmented
            label="Pages to scrape"
            value={form.paginationMode as PaginationMode}
            onChange={(paginationMode) => set({ paginationMode })}
            options={[
              { value: "current", label: "This page" },
              { value: "next", label: "Plus next page" },
              { value: "all", label: "Follow pages" },
            ]}
          />
          {form.paginationMode === "all" && (
            <label className="flex items-center gap-2 text-sm">
              Up to
              <input
                type="number"
                min={1}
                max={10}
                value={form.pageLimit ?? 3}
                onChange={(event) => set({ pageLimit: Math.min(10, Math.max(1, Number(event.target.value) || 1)) })}
                className="num h-8 w-16 rounded-md border border-input bg-card px-2 text-right"
              />
              pages
            </label>
          )}
        </div>
      </Section>

      <Section title="When to check">
        <Field label="Check" htmlFor={ids.interval}>
          <select
            id={ids.interval}
            className={cn(inputClass, "max-w-xs")}
            value={form.intervalMinutes}
            onChange={(event) => set({ intervalMinutes: Number(event.target.value) })}
          >
            {presets.map((preset) => (
              <option key={preset.minutes} value={preset.minutes}>
                {preset.label}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label="Match rows by column"
          htmlFor={ids.key}
          hint="Optional. The column that identifies a row between checks, such as a link or product code. Left empty, Scrapable picks one."
        >
          <input
            id={ids.key}
            className={cn(inputClass, "max-w-xs font-mono")}
            value={form.keyField ?? ""}
            placeholder="link"
            spellCheck={false}
            onChange={(event) => set({ keyField: event.target.value })}
          />
        </Field>
        <label className="flex items-center gap-2.5 text-sm">
          <Switch checked={form.enabled ?? true} onCheckedChange={(enabled) => set({ enabled })} />
          Active (checks run on schedule)
        </label>
      </Section>

      <Section title="Alerts">
        <Segmented
          label="When to alert"
          value={form.notifyOn ?? "changes"}
          onChange={(notifyOn) => set({ notifyOn })}
          options={[
            { value: "changes", label: "When something changes" },
            { value: "every_run", label: "After every check" },
          ]}
        />
        <Field
          label="Webhook"
          htmlFor={ids.webhook}
          hint="Receives a POST for each alert. Slack and Discord incoming-webhook addresses get a message they can display."
        >
          <input
            id={ids.webhook}
            className={cn(inputClass, "font-mono")}
            value={form.webhookUrl ?? ""}
            placeholder="https://hooks.slack.com/services/..."
            spellCheck={false}
            onChange={(event) => set({ webhookUrl: event.target.value })}
          />
        </Field>
        <Field
          label="Email"
          htmlFor={ids.email}
          hint={emailEnabled ? undefined : "Email needs SMTP settings on the server (see .env.example)."}
        >
          <input
            id={ids.email}
            type="email"
            className={cn(inputClass, "max-w-sm")}
            value={form.email ?? ""}
            placeholder="you@example.com"
            disabled={!emailEnabled}
            onChange={(event) => set({ email: event.target.value })}
          />
        </Field>
        <p className="text-sm text-muted-foreground">
          If checks keep failing you get one alert after three failures, and the monitor pauses itself after
          ten.
        </p>
      </Section>

      <div className="mt-10 flex gap-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving" : monitor ? "Save changes" : "Create monitor"}
        </Button>
        <Button variant="secondary" onClick={() => navigate(monitor ? `/monitors/${monitor.id}` : "/monitors")}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-10 space-y-5">
      <h2 className="text-lg font-bold tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

function Field({ label, htmlFor, hint, children }: { label: string; htmlFor: string; hint?: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="text-sm font-medium">
        {label}
      </label>
      <div className="mt-1.5">{children}</div>
      {hint && <p className="mt-1.5 text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}
