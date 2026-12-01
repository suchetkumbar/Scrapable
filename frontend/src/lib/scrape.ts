import { apiRequest } from "@/lib/api/client";
import type { PaginationMode, ScrapeJobStatus, StoredResult } from "@/lib/api/types";

export type {
  ClassificationResult,
  PaginationMode,
  PaginationReport,
  ScrapeJobState,
  ScrapeJobStatus,
  ScrapeResult,
} from "@/lib/api/types";

export interface StartScrapeJobInput {
  url: string;
  paginationMode: PaginationMode;
  pageLimit: number;
  enableInfiniteScroll: boolean;
}

const jobPath = (jobId: string) => `/scrape/jobs/${encodeURIComponent(jobId)}`;

export function startScrapeJob(payload: StartScrapeJobInput): Promise<ScrapeJobStatus> {
  return apiRequest<ScrapeJobStatus>("/scrape/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getScrapeJob(jobId: string, init?: RequestInit): Promise<ScrapeJobStatus> {
  return apiRequest<ScrapeJobStatus>(jobPath(jobId), init);
}

export function cancelScrapeJob(jobId: string): Promise<ScrapeJobStatus> {
  return apiRequest<ScrapeJobStatus>(`${jobPath(jobId)}/cancel`, { method: "POST" });
}

export function getStoredResult(resultId: string): Promise<StoredResult> {
  return apiRequest<StoredResult>(`/results/${encodeURIComponent(resultId)}`);
}

export const jobEventsPath = (jobId: string) => `${jobPath(jobId)}/events`;
