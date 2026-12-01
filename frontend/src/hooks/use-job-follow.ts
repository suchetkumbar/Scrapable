import { useEffect, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { followJob } from "@/lib/api/job-stream";
import type { ScrapeJobStatus } from "@/lib/scrape";

export type FollowError = { kind: "not-found" } | { kind: "error"; message: string };

/** Follows a job live (SSE with polling fallback) and returns its latest status. */
export function useJobFollow(jobId: string) {
  const [status, setStatus] = useState<ScrapeJobStatus | null>(null);
  const [error, setError] = useState<FollowError | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setStatus(null);
    setError(null);

    followJob(jobId, { onStatus: setStatus, signal: controller.signal }).catch((caught: unknown) => {
      if (controller.signal.aborted) return;
      if (caught instanceof ApiError && caught.status === 404) setError({ kind: "not-found" });
      else setError({ kind: "error", message: caught instanceof Error ? caught.message : "Lost track of the scrape." });
    });

    return () => controller.abort();
  }, [jobId]);

  return { status, error };
}
