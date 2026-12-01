import type { ScrapeJobStatus } from "@/lib/scrape";
import { cn } from "@/lib/utils";

/** The highlighter sweeping across the bar as the scraper works through the page. */
export function ProgressSweep({ status, className }: { status: ScrapeJobStatus | null; className?: string }) {
  const progress = status?.progress ?? 0;
  const pages = status ? `Page ${Math.min(status.pagesCompleted + 1, status.pagesTarget)} of ${status.pagesTarget}` : null;

  return (
    <div className={className}>
      <div
        role="progressbar"
        aria-label="Scrape progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
        aria-valuetext={status?.stage}
        className="relative h-9 overflow-hidden rounded-md bg-surface"
      >
        <div
          className={cn(
            "mark absolute inset-y-1 left-1 m-0 p-0 transition-[width] duration-500 ease-out",
            status?.state === "queued" && "animate-pulse"
          )}
          style={{ width: `calc(${Math.max(progress, 3)}% - 0.5rem)` }}
        />
      </div>
      <div className="mt-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1" aria-live="polite">
        <p className="font-medium">{status?.stage ?? "Submitting..."}</p>
        <p className="num text-sm text-muted-foreground">
          {status?.state === "running" && pages ? `${pages}, ` : ""}
          {progress}%
        </p>
      </div>
    </div>
  );
}
