import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Pencil, Play, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { RunTimeline } from "@/components/monitors/RunTimeline";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import { Switch } from "@/components/ui/switch";
import { ApiError } from "@/lib/api/client";
import type { Monitor } from "@/lib/api/types";
import { formatDateTime, hostname, intervalLabel, timeAgo } from "@/lib/format";
import {
  deleteMonitor,
  getMonitor,
  listMonitorRuns,
  monitorStatus,
  runMonitor,
  testMonitorAlert,
  toInput,
  updateMonitor,
} from "@/lib/monitors";
import { EmptyPage } from "@/pages/NotFound";
import { StatusText } from "@/components/monitors/StatusText";

export default function MonitorDetailPage() {
  const { monitorId = "" } = useParams();
  const monitor = useQuery({
    queryKey: ["monitor", monitorId],
    queryFn: () => getMonitor(monitorId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 2,
    refetchInterval: 15000,
  });

  if (monitor.isPending) return <p className="pt-16 text-muted-foreground">Loading monitor...</p>;
  if (monitor.isError) {
    return monitor.error instanceof ApiError && monitor.error.status === 404 ? (
      <EmptyPage title="This monitor doesn't exist" body="It may have been deleted." />
    ) : (
      <EmptyPage title="Couldn't load this monitor" body={monitor.error.message} />
    );
  }
  return <MonitorView monitor={monitor.data} />;
}

function MonitorView({ monitor }: { monitor: Monitor }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const status = monitorStatus(monitor);

  const runs = useInfiniteQuery({
    queryKey: ["monitor-runs", monitor.id],
    queryFn: ({ pageParam }) => listMonitorRuns(monitor.id, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.nextCursor,
    // Poll quickly while a check is in progress, otherwise occasionally.
    refetchInterval: (query) =>
      query.state.data?.pages[0]?.items.some((run) => run.status === "running") ? 2000 : 30000,
  });
  const items = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const running = items[0]?.status === "running";

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["monitor", monitor.id] });
    void queryClient.invalidateQueries({ queryKey: ["monitor-runs", monitor.id] });
    void queryClient.invalidateQueries({ queryKey: ["monitors"] });
  };

  const checkNow = useMutation({
    mutationFn: () => runMonitor(monitor.id),
    onSuccess: () => {
      toast.success("Check started");
      refresh();
    },
    onError: (error) => toast.error("Couldn't start a check", { description: error.message }),
  });

  const toggle = useMutation({
    mutationFn: (enabled: boolean) => updateMonitor(monitor.id, { ...toInput(monitor), enabled }),
    onSuccess: (saved) => {
      queryClient.setQueryData(["monitor", monitor.id], saved);
      toast.success(saved.enabled ? "Monitor resumed" : "Monitor paused");
      refresh();
    },
    onError: (error) => toast.error("Couldn't update the monitor", { description: error.message }),
  });

  const testAlert = useMutation({
    mutationFn: () => testMonitorAlert(monitor.id),
    onSuccess: (outcome) => {
      for (const [channel, result] of Object.entries(outcome.channels)) {
        const name = channel === "webhook" ? "Webhook" : "Email";
        if (result === "sent") toast.success(`${name}: test alert sent`);
        else toast.error(`${name}: ${result}`);
      }
    },
    onError: (error) => toast.error("Couldn't send a test alert", { description: error.message }),
  });

  const remove = useMutation({
    mutationFn: () => deleteMonitor(monitor.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["monitors"] });
      toast.success("Monitor deleted");
      navigate("/monitors");
    },
    onError: (error) => toast.error("Couldn't delete the monitor", { description: error.message }),
  });

  const channels = [
    monitor.webhookUrl ? `webhook at ${hostname(monitor.webhookUrl)}` : null,
    monitor.email ? `email to ${monitor.email}` : null,
  ].filter(Boolean);

  return (
    <article className="pt-12">
      <header>
        <p className="text-muted-foreground">
          {intervalLabel(monitor.intervalMinutes)}
          {monitor.recipeName ? `, extracting with ${monitor.recipeName}` : ", automatic detection"}
        </p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight sm:text-4xl">{monitor.name}</h1>
        <a
          href={monitor.url}
          target="_blank"
          rel="noreferrer noopener"
          className="mt-2 inline-block break-all font-mono text-sm text-primary hover:underline"
        >
          {monitor.url}
        </a>

        <p className="mt-4 text-sm">
          <StatusText tone={status.tone}>{status.label}</StatusText>
          {monitor.lastRunAt && (
            <span className="text-muted-foreground">
              . Last checked{" "}
              <time dateTime={monitor.lastRunAt} title={formatDateTime(monitor.lastRunAt)}>
                {timeAgo(monitor.lastRunAt)}
              </time>
            </span>
          )}
          {monitor.enabled && monitor.nextRunAt && (
            <span className="text-muted-foreground">
              , next{" "}
              <time dateTime={monitor.nextRunAt} title={formatDateTime(monitor.nextRunAt)}>
                {timeAgo(monitor.nextRunAt)}
              </time>
            </span>
          )}
          <span className="text-muted-foreground">.</span>
        </p>

        <div className="mt-6 flex flex-wrap items-center gap-2">
          <Button onClick={() => checkNow.mutate()} disabled={checkNow.isPending || running}>
            <Play aria-hidden="true" />
            {running ? "Checking" : "Check now"}
          </Button>
          <Link to={`/monitors/${monitor.id}/edit`} className={buttonClasses("secondary")}>
            <Pencil aria-hidden="true" />
            Edit
          </Link>
          <label className="ml-1 flex items-center gap-2 px-2 text-sm">
            <Switch
              checked={monitor.enabled}
              disabled={toggle.isPending}
              onCheckedChange={(enabled) => toggle.mutate(enabled)}
            />
            Active
          </label>
          <ConfirmDialog
            title="Delete this monitor?"
            description="Its schedule and the history of checks are removed. Results you opened stay in place."
            confirmLabel="Delete monitor"
            onConfirm={() => remove.mutate()}
            trigger={
              <Button variant="ghost" className="text-muted-foreground hover:text-destructive">
                <Trash2 aria-hidden="true" />
                Delete
              </Button>
            }
          />
        </div>

        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-lg bg-surface px-4 py-3 text-sm">
          <Bell className="size-4 text-muted-foreground" aria-hidden="true" />
          {channels.length ? (
            <>
              <span>
                Alerts {monitor.notifyOn === "every_run" ? "after every check" : "when something changes"}, by{" "}
                {channels.join(" and ")}.
              </span>
              <Button variant="secondary" size="sm" onClick={() => testAlert.mutate()} disabled={testAlert.isPending}>
                Send a test alert
              </Button>
            </>
          ) : (
            <span className="text-muted-foreground">
              No alerts set up; changes only appear here.{" "}
              <Link to={`/monitors/${monitor.id}/edit`} className="text-primary underline-offset-4 hover:underline">
                Add a webhook or email
              </Link>
            </span>
          )}
        </div>
      </header>

      <section aria-labelledby="checks-heading" className="mt-12">
        <h2 id="checks-heading" className="text-lg font-bold tracking-tight">
          Checks
        </h2>
        <div className="mt-4">
          {runs.isError && (
            <p role="alert" className="text-destructive">
              Couldn't load checks: {runs.error.message}
            </p>
          )}
          {items.length > 0 ? (
            <RunTimeline runs={items} />
          ) : (
            runs.isSuccess && (
              <p className="rounded-lg bg-surface p-5 text-muted-foreground">
                No checks yet. {monitor.enabled ? "The first one starts shortly, or" : "Turn the monitor on, or"} choose
                Check now.
              </p>
            )
          )}
          {runs.hasNextPage && (
            <Button
              variant="secondary"
              className="mt-4"
              onClick={() => runs.fetchNextPage()}
              disabled={runs.isFetchingNextPage}
            >
              {runs.isFetchingNextPage ? "Loading" : "Show older checks"}
            </Button>
          )}
        </div>
      </section>
    </article>
  );
}
