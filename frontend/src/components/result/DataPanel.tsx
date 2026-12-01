import { BookmarkPlus, Download } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { DatasetTable } from "@/components/data/DatasetTable";
import { Empty, SearchField, Toolbar } from "@/components/result/shared";
import { Button } from "@/components/ui/button";
import type { Dataset, ScrapeResult } from "@/lib/api/types";
import { draftFromDataset, rowMatches, type RecipeDraftState } from "@/lib/datasets";
import { datasetCsv, datasetJson, downloadText, exportFileName } from "@/lib/export";
import { plural } from "@/lib/format";
import { cn } from "@/lib/utils";

const SOURCE_TEXT: Record<Dataset["source"], string> = {
  recipe: "Extracted with your recipe",
  detected: "Found automatically: repeated items on the page",
  structured_data: "From schema.org data embedded in the page",
};

export function DataPanel({ result }: { result: ScrapeResult }) {
  const datasets = result.datasets ?? [];
  const [selectedKey, setSelectedKey] = useState(datasets[0]?.key);
  const [query, setQuery] = useState("");
  const navigate = useNavigate();

  const dataset = datasets.find((item) => item.key === selectedKey) ?? datasets[0];
  const rows = useMemo(() => (dataset ? dataset.rows.filter((row) => rowMatches(row, query)) : []), [dataset, query]);

  if (!dataset) {
    return (
      <Empty>
        No repeated items or embedded data were found on this page. Create a recipe to choose exactly what to
        extract.
      </Empty>
    );
  }

  const download = (extension: "csv" | "json") => {
    const name = exportFileName(result, `${dataset.label}`.toLowerCase().replace(/[^a-z0-9]+/g, "-"), extension);
    downloadText(
      name,
      extension === "csv" ? datasetCsv(dataset) : datasetJson(dataset),
      extension === "csv" ? "text/csv;charset=utf-8" : "application/json"
    );
    toast.success(`Downloaded ${name}`);
  };

  const pageUrl = result.pagination.pageSummaries[0]?.finalUrl ?? result.finalUrl;
  const canSave = dataset.source !== "structured_data" && Boolean(dataset.itemSelector);

  return (
    <div>
      {datasets.length > 1 && (
        <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label="Datasets on this page">
          {datasets.map((item) => (
            <button
              key={item.key}
              type="button"
              aria-pressed={item.key === dataset.key}
              onClick={() => {
                setSelectedKey(item.key);
                setQuery("");
              }}
              className={cn(
                "rounded-lg border px-3 py-2 text-left text-sm transition-colors",
                item.key === dataset.key ? "border-foreground bg-card" : "border-input hover:bg-surface"
              )}
            >
              <span className={cn("font-semibold", item.key === dataset.key && "mark")}>{item.label}</span>
              <span className="num ml-2 text-muted-foreground">{item.totalRows.toLocaleString()}</span>
            </button>
          ))}
        </div>
      )}

      <div className="mb-5">
        <h2 className="text-lg font-bold tracking-tight">{dataset.label}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {SOURCE_TEXT[dataset.source]}
          {dataset.itemSelector && (
            <>
              {". Items match "}
              <code className="rounded bg-surface px-1 font-mono text-xs text-foreground">{dataset.itemSelector}</code>
            </>
          )}
          .
        </p>
        {dataset.totalRows > dataset.rows.length && (
          <p className="mt-1 text-sm text-muted-foreground">
            Showing the first {dataset.rows.length.toLocaleString()} of {dataset.totalRows.toLocaleString()} items.
            Raise "Keep up to" in More options to collect more.
          </p>
        )}
        {(dataset.errors ?? []).length > 0 && (
          <ul role="alert" className="mt-3 space-y-1 rounded-lg border-l-4 border-destructive bg-card px-4 py-3 text-sm">
            {(dataset.errors ?? []).map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        )}
      </div>

      <Toolbar>
        <SearchField label={`Search ${dataset.label}`} placeholder="Search rows" value={query} onChange={setQuery} />
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {plural(rows.length, "row")}
        </p>
        <div className="ml-auto flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => download("csv")} disabled={!dataset.rows.length}>
            <Download aria-hidden="true" />
            CSV
          </Button>
          <Button variant="secondary" size="sm" onClick={() => download("json")} disabled={!dataset.rows.length}>
            <Download aria-hidden="true" />
            JSON
          </Button>
          {canSave && (
            <Button
              size="sm"
              onClick={() =>
                navigate("/recipes/new", {
                  state: { draft: draftFromDataset(dataset, pageUrl), testUrl: pageUrl } satisfies RecipeDraftState,
                })
              }
            >
              <BookmarkPlus aria-hidden="true" />
              {dataset.source === "recipe" ? "Save a copy as recipe" : "Save as recipe"}
            </Button>
          )}
        </div>
      </Toolbar>

      {dataset.rows.length === 0 ? (
        <Empty>No items matched {dataset.itemSelector ? "the item selector" : "on this page"}.</Empty>
      ) : rows.length === 0 ? (
        <Empty>No rows match "{query}".</Empty>
      ) : (
        <DatasetTable dataset={dataset} rows={rows} query={query} />
      )}
    </div>
  );
}
