import { Link } from "react-router-dom";

import type { DatasetValue, MonitorRun, MonitorRunDiff } from "@/lib/api/types";
import { formatDateTime, plural, timeAgo } from "@/lib/format";
import { cn } from "@/lib/utils";

const show = (value: DatasetValue | undefined) =>
  value === null || value === undefined || (Array.isArray(value) && value.length === 0)
    ? "(empty)"
    : Array.isArray(value)
      ? value.join(", ")
      : value;

/** Every check of a monitor, newest first, with what changed in each. */
export function RunTimeline({ runs }: { runs: MonitorRun[] }) {
  return (
    <ol className="space-y-3">
      {runs.map((run) => (
        <li key={run.id} className="rounded-lg border bg-card">
          <RunEntry run={run} />
        </li>
      ))}
    </ol>
  );
}

function RunEntry({ run }: { run: MonitorRun }) {
  const counts = run.summary;
  return (
    <div className="px-4 py-3.5">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <p className="font-semibold">
          <RunHeadline run={run} />
        </p>
        <time className="text-sm text-muted-foreground" dateTime={run.startedAt} title={formatDateTime(run.startedAt)}>
          {timeAgo(run.startedAt)}
        </time>
        <span className="ml-auto flex items-center gap-4 text-sm">
          {run.notificationStatus === "sent" && <span className="text-muted-foreground">Alert sent</span>}
          {run.notificationStatus === "failed" && (
            <span className="text-destructive" title={run.notificationError ?? undefined}>
              Alert failed
            </span>
          )}
          {run.resultId && (
            <Link to={`/r/${run.resultId}`} className="text-primary underline-offset-4 hover:underline">
              View result
            </Link>
          )}
        </span>
      </div>
      {run.note && <p className="mt-1 text-sm text-muted-foreground">{run.note}</p>}
      {run.error && <p className="mt-1 text-sm text-destructive">{run.error}</p>}
      {run.notificationStatus === "failed" && run.notificationError && (
        <p className="mt-1 text-sm text-muted-foreground">Alert problem: {run.notificationError}</p>
      )}
      {counts && run.status !== "failed" && run.status !== "running" && (
        <p className="num mt-1 text-sm text-muted-foreground">{plural(counts.total, "row")} in this check.</p>
      )}
      {run.diff && <DiffDetails diff={run.diff} />}
    </div>
  );
}

function RunHeadline({ run }: { run: MonitorRun }) {
  const counts = run.summary;
  switch (run.status) {
    case "running":
      return <span className="text-muted-foreground">Checking now...</span>;
    case "failed":
      return <span className="text-destructive">Check failed</span>;
    case "first":
      return <>Baseline recorded</>;
    case "unchanged":
      return <span className="text-muted-foreground">No changes</span>;
    case "changed": {
      const parts = [
        counts?.added ? `${counts.added} added` : null,
        counts?.removed ? `${counts.removed} removed` : null,
        counts?.changed ? `${counts.changed} changed` : null,
      ].filter(Boolean);
      return <span className="mark">{parts.join(", ")}</span>;
    }
  }
}

function DiffDetails({ diff }: { diff: MonitorRunDiff }) {
  const labelColumn = diff.columns.find((column) => column.attribute !== "href" && column.attribute !== "src") ?? diff.columns[0];
  const rowName = (row: Record<string, DatasetValue>) => show(row[labelColumn?.key ?? ""] ?? row[diff.keyField ?? ""]);

  return (
    <details className="group mt-3">
      <summary className="cursor-pointer text-sm text-primary underline-offset-4 hover:underline">
        Show changes in {diff.datasetLabel}
      </summary>
      <div className="mt-3 space-y-4 text-sm">
        {diff.changed.length > 0 && (
          <ChangeGroup title="Changed">
            {diff.changed.map((change) => (
              <li key={change.key}>
                <p className="font-medium">{rowName(change.row)}</p>
                <ul className="mt-1 space-y-0.5 pl-4">
                  {change.fields.map((field) => (
                    <li key={field.field}>
                      <span className="text-muted-foreground">{field.label}: </span>
                      <del className="text-muted-foreground">{show(field.before)}</del>{" "}
                      <span aria-hidden="true">→</span> <ins className="mark no-underline">{show(field.after)}</ins>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ChangeGroup>
        )}
        {diff.added.length > 0 && (
          <ChangeGroup title="Added">
            {diff.added.map((row, index) => (
              <li key={index}>
                <ins className="mark no-underline">{rowName(row)}</ins>
              </li>
            ))}
          </ChangeGroup>
        )}
        {diff.removed.length > 0 && (
          <ChangeGroup title="Removed">
            {diff.removed.map((row, index) => (
              <li key={index}>
                <del className="text-muted-foreground">{rowName(row)}</del>
              </li>
            ))}
          </ChangeGroup>
        )}
      </div>
    </details>
  );
}

function ChangeGroup({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h4 className={cn("font-semibold")}>{title}</h4>
      <ul className="mt-1.5 space-y-1.5">{children}</ul>
    </section>
  );
}
