import { apiRequest } from "@/lib/api/client";

export interface BackendHealth {
  service: string;
  status: "ok" | "degraded";
  version: string;
  timestamp: string;
  browser: {
    browser: string;
    installed: boolean;
  };
  capacity: {
    max_concurrent_jobs: number;
    running_jobs: number;
    queued_jobs: number;
  };
}

export function getBackendHealth(): Promise<BackendHealth> {
  return apiRequest<BackendHealth>("/system/health");
}
