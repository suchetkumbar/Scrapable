import { useCallback, useEffect, useRef, useState } from "react";

import { followJob } from "@/lib/api/job-stream";
import {
  cancelScrapeJob,
  getScrapeJob,
  startScrapeJob,
  type ScrapeJobStatus,
  type ScrapeResult,
  type StartScrapeJobInput,
} from "@/lib/scrape";

export type ScrapeOutcome =
  | { kind: "completed"; result: ScrapeResult }
  | { kind: "cancelled" }
  | { kind: "failed"; message: string }
  | { kind: "aborted" };

const isAbort = (error: unknown) => error instanceof DOMException && error.name === "AbortError";

/**
 * Owns the lifecycle of one scrape at a time: submit, follow live progress, fetch the result and
 * cancel. Leaving the page aborts the stream and cancels the server-side job.
 */
export function useScrapeRunner() {
  const [status, setStatus] = useState<ScrapeJobStatus | null>(null);
  const [result, setResult] = useState<ScrapeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);

  const controllerRef = useRef<AbortController | null>(null);
  const jobIdRef = useRef<string | null>(null);

  useEffect(
    () => () => {
      controllerRef.current?.abort();
      const jobId = jobIdRef.current;
      if (jobId) void cancelScrapeJob(jobId).catch(() => undefined);
    },
    []
  );

  const start = useCallback(async (input: StartScrapeJobInput): Promise<ScrapeOutcome> => {
    if (controllerRef.current) return { kind: "aborted" };

    const controller = new AbortController();
    controllerRef.current = controller;
    setIsRunning(true);
    setError(null);
    setResult(null);
    setStatus(null);

    try {
      const job = await startScrapeJob(input);
      jobIdRef.current = job.jobId;
      setStatus(job);

      const final = await followJob(job.jobId, { onStatus: setStatus, signal: controller.signal });

      if (final.state === "cancelled") return { kind: "cancelled" };
      if (final.state === "failed") throw new Error(final.error || "The scrape failed unexpectedly.");

      const complete = final.result ? final : await getScrapeJob(job.jobId, { signal: controller.signal });
      if (!complete.result) throw new Error("The scrape finished without a result.");
      setStatus(complete);
      setResult(complete.result);
      return { kind: "completed", result: complete.result };
    } catch (caught) {
      if (isAbort(caught)) return { kind: "aborted" };
      const message = caught instanceof Error ? caught.message : "The scrape failed unexpectedly.";
      setError(message);
      return { kind: "failed", message };
    } finally {
      jobIdRef.current = null;
      if (controllerRef.current === controller) controllerRef.current = null;
      setIsRunning(false);
    }
  }, []);

  const cancel = useCallback(async (): Promise<string | null> => {
    const jobId = jobIdRef.current;
    if (!jobId) return null;

    setIsCancelling(true);
    try {
      setStatus(await cancelScrapeJob(jobId));
      return null;
    } catch (caught) {
      return caught instanceof Error ? caught.message : "Could not cancel the scrape.";
    } finally {
      setIsCancelling(false);
    }
  }, []);

  return { status, result, error, isRunning, isCancelling, start, cancel };
}
