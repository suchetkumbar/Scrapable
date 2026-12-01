import { Trash2 } from "lucide-react";
import { Link } from "react-router-dom";

import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Highlight } from "@/components/Highlight";
import type { ResultSummary } from "@/lib/api/types";
import { formatDateTime, hostname, plural, timeAgo } from "@/lib/format";

interface ResultRowsProps {
  items: ResultSummary[];
  query?: string;
  onDelete?: (item: ResultSummary) => void;
}

export function ResultRows({ items, query = "", onDelete }: ResultRowsProps) {
  return (
    <ul className="divide-y rounded-lg border bg-card">
      {items.map((item) => (
        <li key={item.id} className="group relative flex items-start gap-4 px-4 py-3.5 transition-colors hover:bg-surface">
          <div className="min-w-0 flex-1">
            <Link to={`/r/${item.id}`} className="font-semibold after:absolute after:inset-0 focus-visible:outline-none">
              <Highlight text={item.title || hostname(item.finalUrl)} query={query} />
            </Link>
            <p className="mt-0.5 truncate font-mono text-xs text-muted-foreground">
              <Highlight text={item.url.replace(/^https?:\/\//, "")} query={query} />
            </p>
          </div>
          <dl className="hidden shrink-0 grid-cols-[auto_auto_6.5rem] items-baseline gap-x-5 text-sm text-muted-foreground md:grid">
            <dt className="sr-only">Category</dt>
            <dd>{item.categoryLabel}</dd>
            <dt className="sr-only">Pages</dt>
            <dd className="num">{plural(item.pagesScraped, "page")}</dd>
            <dt className="sr-only">Scraped</dt>
            <dd className="text-right">
              <time dateTime={item.createdAt} title={formatDateTime(item.createdAt)}>
                {timeAgo(item.createdAt)}
              </time>
            </dd>
          </dl>
          {onDelete && (
            <ConfirmDialog
              title="Delete this result?"
              description={`The scrape of ${hostname(item.finalUrl)} and its data will be removed from your history.`}
              confirmLabel="Delete result"
              onConfirm={() => onDelete(item)}
              trigger={
                <button
                  type="button"
                  aria-label={`Delete ${item.title || item.finalUrl}`}
                  className="relative z-10 -my-1 rounded-md p-1.5 text-muted-foreground opacity-60 transition hover:bg-background hover:text-destructive group-hover:opacity-100 focus-visible:opacity-100"
                >
                  <Trash2 className="size-4" />
                </button>
              }
            />
          )}
        </li>
      ))}
    </ul>
  );
}
