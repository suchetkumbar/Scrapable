import { apiRequest } from "@/lib/api/client";
import type {
  ActiveJobs,
  PaginationMode,
  RecipeField,
  ResultList,
  ScrapeJobStatus,
  StoredResult,
} from "@/lib/api/types";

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
  timeoutMs?: number;
  renderDelayMs?: number;
  maxItems?: number;
  recipeId?: string;
  recipe?: RecipeSpecInput;
  detectLists?: boolean;
  preview?: boolean;
}

export interface RecipeSpecInput {
  name?: string | null;
  itemSelector: string;
  fields: RecipeField[];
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

export interface ListResultsParams {
  q?: string;
  category?: string;
  cursor?: string | null;
  limit?: number;
}

export function listResults(params: ListResultsParams = {}): Promise<ResultList> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.category) search.set("category", params.category);
  if (params.cursor) search.set("cursor", params.cursor);
  if (params.limit) search.set("limit", String(params.limit));
  const query = search.toString();
  return apiRequest<ResultList>(`/results${query ? `?${query}` : ""}`);
}

export async function deleteResult(resultId: string): Promise<void> {
  await apiRequest<void>(`/results/${encodeURIComponent(resultId)}`, { method: "DELETE" });
}

export function listActiveJobs(): Promise<ActiveJobs> {
  return apiRequest<ActiveJobs>("/scrape/jobs");
}
