import { apiRequest } from "@/lib/api/client";
import type { Monitor, MonitorInput, MonitorRun } from "@/lib/api/types";

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
const monitorPath = (id: string) => `/monitors/${encodeURIComponent(id)}`;

export const INTERVAL_PRESETS = [
  { minutes: 15, label: "Every 15 minutes" },
  { minutes: 30, label: "Every 30 minutes" },
  { minutes: 60, label: "Every hour" },
  { minutes: 360, label: "Every 6 hours" },
  { minutes: 720, label: "Every 12 hours" },
  { minutes: 1440, label: "Every day" },
  { minutes: 10080, label: "Every week" },
] as const;

export const listMonitors = () => apiRequest<{ items: Monitor[] }>("/monitors").then((data) => data.items);
export const getMonitor = (id: string) => apiRequest<Monitor>(monitorPath(id));
export const createMonitor = (input: MonitorInput) => apiRequest<Monitor>("/monitors", json("POST", input));
export const updateMonitor = (id: string, input: MonitorInput) =>
  apiRequest<Monitor>(monitorPath(id), json("PUT", input));
export const deleteMonitor = (id: string) => apiRequest<void>(monitorPath(id), { method: "DELETE" });
export const runMonitor = (id: string) => apiRequest<MonitorRun>(`${monitorPath(id)}/run`, { method: "POST" });
export const testMonitorAlert = (id: string) =>
  apiRequest<{ channels: Record<string, string> }>(`${monitorPath(id)}/test-notification`, { method: "POST" });
export const listMonitorRuns = (id: string, cursor?: string | null) =>
  apiRequest<{ items: MonitorRun[]; nextCursor: string | null }>(
    `${monitorPath(id)}/runs${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`
  );

/** The editable fields of a saved monitor, for PUT requests. */
export function toInput(monitor: Monitor): MonitorInput {
  return {
    name: monitor.name,
    url: monitor.url,
    recipeId: monitor.recipeId ?? null,
    paginationMode: monitor.paginationMode,
    pageLimit: monitor.pageLimit,
    enableInfiniteScroll: monitor.enableInfiniteScroll,
    intervalMinutes: monitor.intervalMinutes,
    enabled: monitor.enabled,
    keyField: monitor.keyField ?? null,
    notifyOn: monitor.notifyOn,
    webhookUrl: monitor.webhookUrl ?? null,
    email: monitor.email ?? null,
  };
}

/** One short line describing where a monitor stands. */
export function monitorStatus(monitor: Monitor): { label: string; tone: "changed" | "ok" | "failed" | "paused" | "new" } {
  if (!monitor.enabled) {
    return { label: monitor.consecutiveFailures ? "Paused after repeated failures" : "Paused", tone: "paused" };
  }
  if (monitor.lastStatus === "failed") {
    return { label: `Failing (${monitor.consecutiveFailures} in a row)`, tone: "failed" };
  }
  if (!monitor.lastRunAt) return { label: "Waiting for its first check", tone: "new" };
  if (monitor.lastStatus === "changed") return { label: "Changed at the last check", tone: "changed" };
  return { label: "No changes at the last check", tone: "ok" };
}
