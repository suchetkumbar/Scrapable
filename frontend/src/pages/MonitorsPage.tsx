import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Link } from "react-router-dom";

import { buttonClasses } from "@/components/ui/button-classes";
import type { Monitor } from "@/lib/api/types";
import { formatDateTime, hostname, intervalLabel, timeAgo } from "@/lib/format";
import { StatusText } from "@/components/monitors/StatusText";
import { listMonitors, monitorStatus } from "@/lib/monitors";

export default function MonitorsPage() {
  const monitors = useQuery({ queryKey: ["monitors"], queryFn: listMonitors, refetchInterval: 30000 });

  return (
    <section className="pt-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">Monitors</h1>
          <p className="mt-2 max-w-prose text-muted-foreground">
            A monitor scrapes a page on a schedule and tells you what changed since the last check: new rows,
            removed rows, and edited values.
          </p>
        </div>
        <Link to="/monitors/new" className={buttonClasses("primary")}>
          <Plus aria-hidden="true" />
          New monitor
        </Link>
      </div>

      <div className="mt-8">
        {monitors.isError && (
          <p role="alert" className="text-destructive">
            Couldn't load monitors: {monitors.error.message}
          </p>
        )}
        {monitors.data && monitors.data.length > 0 && (
          <ul className="divide-y rounded-lg border bg-card">
            {monitors.data.map((monitor) => (
              <MonitorRow key={monitor.id} monitor={monitor} />
            ))}
          </ul>
        )}
        {monitors.data?.length === 0 && (
          <div className="rounded-lg bg-surface p-5">
            <p className="font-medium">No monitors yet.</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Open any result and choose Monitor this page, or create one here. Prices, listings, job boards
              and changelogs are all good candidates.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

function MonitorRow({ monitor }: { monitor: Monitor }) {
  const status = monitorStatus(monitor);
  return (
    <li className="relative flex flex-wrap items-center gap-x-6 gap-y-1 px-4 py-3.5 transition-colors hover:bg-surface">
      <div className="min-w-0 flex-1">
        <Link to={`/monitors/${monitor.id}`} className="font-semibold after:absolute after:inset-0">
          {monitor.name}
        </Link>
        <p className="mt-0.5 truncate font-mono text-xs text-muted-foreground">{hostname(monitor.url)}</p>
      </div>
      <p className="text-sm text-muted-foreground">{intervalLabel(monitor.intervalMinutes)}</p>
      <p className="w-64 text-sm">
        <StatusText tone={status.tone}>{status.label}</StatusText>
        {monitor.lastChangeAt && (
          <span className="block text-xs text-muted-foreground">
            Last change{" "}
            <time dateTime={monitor.lastChangeAt} title={formatDateTime(monitor.lastChangeAt)}>
              {timeAgo(monitor.lastChangeAt)}
            </time>
          </span>
        )}
      </p>
    </li>
  );
}
