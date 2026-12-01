import { apiRequest } from "@/lib/api/client";
import type { BackendHealth } from "@/lib/api/types";

export type { BackendHealth };

export function getBackendHealth(): Promise<BackendHealth> {
  return apiRequest<BackendHealth>("/system/health");
}
