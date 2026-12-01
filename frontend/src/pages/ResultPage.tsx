import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellPlus, Link2, RotateCw, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { DataPanel } from "@/components/result/DataPanel";
import { ExportMenu } from "@/components/result/ExportMenu";
import { ImagesPanel } from "@/components/result/ImagesPanel";
import { JsonPanel } from "@/components/result/JsonPanel";
import { LinksPanel } from "@/components/result/LinksPanel";
import { MetadataPanel } from "@/components/result/MetadataPanel";
import { OverviewPanel } from "@/components/result/OverviewPanel";
import { TablesPanel } from "@/components/result/TablesPanel";
import { TextPanel } from "@/components/result/TextPanel";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError } from "@/lib/api/client";
import type { ScrapeResult } from "@/lib/api/types";
import { formatDateTime, timeAgo } from "@/lib/format";
import { deleteResult, getStoredResult } from "@/lib/scrape";
import { EmptyPage } from "@/pages/NotFound";

export default function ResultPage() {
  const { resultId = "" } = useParams();
  const query = useQuery({
    queryKey: ["result", resultId],
    queryFn: () => getStoredResult(resultId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
    staleTime: Infinity,
  });

  if (query.isPending) {
    return (
      <div className="pt-16" aria-busy="true">
        <div className="h-4 w-40 animate-pulse rounded bg-surface" />
        <div className="mt-4 h-10 w-2/3 animate-pulse rounded bg-surface" />
        <span className="sr-only">Loading result</span>
      </div>
    );
  }
  if (query.isError) {
    return query.error instanceof ApiError && query.error.status === 404 ? (
      <EmptyPage
        title="This result doesn't exist"
        body="It may have been deleted from history, or the link is incomplete."
      />
    ) : (
      <EmptyPage title="Couldn't load this result" body={query.error.message} />
    );
  }

  return (
    <ResultView
      id={query.data.id}
      createdAt={query.data.createdAt}
      recipeId={query.data.recipeId ?? null}
      monitorId={query.data.monitorId ?? null}
      result={query.data.result}
    />
  );
}

interface ResultViewProps {
  id: string;
  createdAt: string;
  recipeId: string | null;
  monitorId: string | null;
  result: ScrapeResult;
}

function ResultView({ id, createdAt, recipeId, monitorId, result }: ResultViewProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => deleteResult(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["results"] });
      toast.success("Result deleted");
      navigate("/history");
    },
    onError: (error) => toast.error("Couldn't delete the result", { description: error.message }),
  });

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      toast.success("Link copied");
    } catch {
      toast.error("Couldn't copy the link");
    }
  };

  const hasData = (result.datasets ?? []).some((dataset) => dataset.rows.length > 0);

  // For multi-page scrapes, link the first page (after redirects), not the last one visited.
  const pageUrl = result.pagination.pageSummaries[0]?.finalUrl ?? result.finalUrl;

  const facts: Array<[string, number]> = [
    ["Pages", result.pagination.pagesScraped],
    ["Headings", result.headings.length],
    ["Paragraphs", result.paragraphs.length],
    ["Links", result.links.length],
    ["Images", result.images.length],
    ["Tables", result.tables.length],
  ];

  return (
    <article className="pt-12">
      <header>
        <p className="text-muted-foreground">
          {result.classification.label}, scraped{" "}
          <time dateTime={createdAt} title={formatDateTime(createdAt)}>
            {timeAgo(createdAt)}
          </time>
        </p>
        <h1 className="mt-2 max-w-[30ch] text-balance text-3xl font-extrabold tracking-tight sm:text-4xl">
          {result.title}
        </h1>
        <a
          href={pageUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="mt-3 inline-block break-all font-mono text-sm text-primary hover:underline"
        >
          {pageUrl}
        </a>
        {result.description && (
          <p className="mt-4 max-w-prose text-lg text-muted-foreground">{result.description}</p>
        )}

        <div className="mt-6 flex flex-wrap gap-2">
          <ExportMenu result={result} />
          <Button variant="secondary" onClick={copyLink}>
            <Link2 aria-hidden="true" />
            Copy link
          </Button>
          <Link to={`/?url=${encodeURIComponent(result.url)}`} className={buttonClasses("secondary")}>
            <RotateCw aria-hidden="true" />
            Scrape again
          </Link>
          {monitorId ? (
            <Link to={`/monitors/${monitorId}`} className={buttonClasses("secondary")}>
              <BellPlus aria-hidden="true" />
              Open its monitor
            </Link>
          ) : (
            <Link
              to={`/monitors/new?${new URLSearchParams({
                url: result.url,
                name: `Changes on ${result.title}`.slice(0, 120),
                ...(recipeId ? { recipe: recipeId } : {}),
              })}`}
              className={buttonClasses("secondary")}
            >
              <BellPlus aria-hidden="true" />
              Monitor this page
            </Link>
          )}
          <ConfirmDialog
            title="Delete this result?"
            description="It will be removed from your history and its link will stop working."
            confirmLabel="Delete result"
            onConfirm={() => remove.mutate()}
            trigger={
              <Button variant="ghost" className="text-muted-foreground hover:text-destructive">
                <Trash2 aria-hidden="true" />
                Delete
              </Button>
            }
          />
        </div>

        <dl className="mt-8 grid grid-cols-3 gap-px overflow-hidden rounded-lg border bg-border md:grid-cols-6">
          {facts.map(([label, value]) => (
            <div key={label} className="bg-card px-4 py-3">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="num mt-0.5 text-xl font-semibold">
                {value.toLocaleString()}
              </dd>
            </div>
          ))}
        </dl>
      </header>

      <Tabs defaultValue={hasData ? "data" : "overview"} className="mt-10">
        <TabsList aria-label="Result sections">
          <TabsTrigger value="data">Data</TabsTrigger>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="text">Text</TabsTrigger>
          <TabsTrigger value="links">Links</TabsTrigger>
          <TabsTrigger value="images">Images</TabsTrigger>
          <TabsTrigger value="tables">Tables</TabsTrigger>
          <TabsTrigger value="metadata">Metadata</TabsTrigger>
          <TabsTrigger value="json">JSON</TabsTrigger>
        </TabsList>
        <TabsContent value="data">
          <DataPanel result={result} />
        </TabsContent>
        <TabsContent value="overview">
          <OverviewPanel result={result} />
        </TabsContent>
        <TabsContent value="text">
          <TextPanel result={result} />
        </TabsContent>
        <TabsContent value="links">
          <LinksPanel result={result} />
        </TabsContent>
        <TabsContent value="images">
          <ImagesPanel result={result} />
        </TabsContent>
        <TabsContent value="tables">
          <TablesPanel result={result} />
        </TabsContent>
        <TabsContent value="metadata">
          <MetadataPanel result={result} />
        </TabsContent>
        <TabsContent value="json">
          <JsonPanel result={result} />
        </TabsContent>
      </Tabs>
    </article>
  );
}
