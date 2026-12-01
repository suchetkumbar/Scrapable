import type { ScrapeResult } from "@/lib/api/types";
import { plural } from "@/lib/format";

export function OverviewPanel({ result }: { result: ScrapeResult }) {
  const { classification, pagination } = result;
  const confidence = Math.round(classification.confidence * 100);

  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <section aria-labelledby="kind-heading">
        <h2 id="kind-heading" className="text-lg font-bold tracking-tight">
          What kind of site this is
        </h2>
        <p className="mt-3 text-2xl font-semibold">{classification.label}</p>
        <div className="mt-3 flex items-center gap-3">
          <div className="h-2 w-40 overflow-hidden rounded-full bg-surface" aria-hidden="true">
            <div className="h-full rounded-full bg-foreground" style={{ width: `${confidence}%` }} />
          </div>
          <span className="num text-sm text-muted-foreground">{confidence}% confident</span>
        </div>
        {classification.rationale.length > 0 && (
          <>
            <h3 className="mt-6 text-sm font-semibold">Why</h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
              {classification.rationale.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </>
        )}
        {classification.alternatives.length > 0 && (
          <p className="mt-4 text-sm text-muted-foreground">
            Could also be:{" "}
            {classification.alternatives
              .map((alternative) => `${alternative.label} (${Math.round(alternative.confidence * 100)}%)`)
              .join(", ")}
          </p>
        )}
      </section>

      <section aria-labelledby="pages-heading">
        <h2 id="pages-heading" className="text-lg font-bold tracking-tight">
          Pages visited
        </h2>
        <p className="mt-3 text-muted-foreground">
          {plural(pagination.pagesScraped, "page")} of {pagination.pagesRequested} requested
          {pagination.supportsInfiniteScroll ? ", with infinite scroll expanded" : ""}.
          {pagination.stoppedReason ? ` ${pagination.stoppedReason}` : ""}
        </p>
        {pagination.pageSummaries.length > 0 && (
          <ol className="mt-4 space-y-2">
            {pagination.pageSummaries.map((page) => (
              <li key={`${page.pageNumber}-${page.finalUrl}`} className="rounded-lg border bg-card px-4 py-3">
                <div className="flex items-baseline gap-3">
                  <span className="num text-sm font-semibold">{page.pageNumber}</span>
                  <a
                    href={page.finalUrl}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="min-w-0 flex-1 truncate font-mono text-sm text-primary hover:underline"
                  >
                    {page.finalUrl.replace(/^https?:\/\//, "")}
                  </a>
                  <span className="num text-xs text-muted-foreground">HTTP {page.statusCode ?? "?"}</span>
                </div>
                <p className="num mt-1 pl-6 text-xs text-muted-foreground">
                  {plural(page.headings, "heading")}, {plural(page.paragraphs, "paragraph")},{" "}
                  {plural(page.links, "link")}, {plural(page.images, "image")}, {plural(page.tables, "table")}
                </p>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
