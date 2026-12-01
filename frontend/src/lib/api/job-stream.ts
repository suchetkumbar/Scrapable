import { apiBaseUrl } from "@/lib/config";
import { getScrapeJob, jobEventsPath } from "@/lib/scrape";
import { TERMINAL_JOB_STATES, type ScrapeJobStatus } from "@/lib/api/types";

export const POLL_INTERVAL_MS = 1000;
/** Consecutive EventSource errors tolerated before switching to polling. */
export const MAX_STREAM_ERRORS = 3;

interface FollowOptions {
  onStatus: (status: ScrapeJobStatus) => void;
  signal: AbortSignal;
}

const abortError = () => new DOMException("The operation was aborted.", "AbortError");

/**
 * Follows a job until it reaches a terminal state and resolves with that final status.
 *
 * Uses Server-Sent Events for instant progress and falls back to polling when EventSource is
 * unavailable or the stream keeps failing (for example behind a proxy that buffers responses).
 */
export function followJob(jobId: string, options: FollowOptions): Promise<ScrapeJobStatus> {
  if (typeof EventSource === "undefined") return pollJob(jobId, options);

  return new Promise((resolve, reject) => {
    const { onStatus, signal } = options;
    if (signal.aborted) return reject(abortError());

    const source = new EventSource(`${apiBaseUrl}${jobEventsPath(jobId)}`, { withCredentials: true });
    let consecutiveErrors = 0;
    let settled = false;

    const finish = (action: () => void) => {
      if (settled) return;
      settled = true;
      source.close();
      signal.removeEventListener("abort", onAbort);
      action();
    };
    const onAbort = () => finish(() => reject(abortError()));
    signal.addEventListener("abort", onAbort);

    source.addEventListener("status", (event) => {
      consecutiveErrors = 0;
      const status = JSON.parse((event as MessageEvent<string>).data) as ScrapeJobStatus;
      onStatus(status);
      if (TERMINAL_JOB_STATES.has(status.state)) finish(() => resolve(status));
    });

    source.onerror = () => {
      consecutiveErrors += 1;
      if (consecutiveErrors >= MAX_STREAM_ERRORS) {
        finish(() => pollJob(jobId, options).then(resolve, reject));
      }
    };
  });
}

export async function pollJob(jobId: string, { onStatus, signal }: FollowOptions): Promise<ScrapeJobStatus> {
  for (;;) {
    if (signal.aborted) throw abortError();
    const status = await getScrapeJob(jobId, { signal });
    onStatus(status);
    if (TERMINAL_JOB_STATES.has(status.state)) return status;
    await sleep(POLL_INTERVAL_MS, signal);
  }
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      window.clearTimeout(timer);
      reject(abortError());
    };
    signal.addEventListener("abort", onAbort, { once: true });
  });
}
