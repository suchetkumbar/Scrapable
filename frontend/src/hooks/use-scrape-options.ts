import { useCallback, useState } from "react";

import type { PaginationMode } from "@/lib/scrape";

export interface ScrapeOptions {
  paginationMode: PaginationMode;
  pageLimit: number;
  enableInfiniteScroll: boolean;
  timeoutMs: number;
  renderDelayMs: number;
  maxItems: number;
}

export const DEFAULT_OPTIONS: ScrapeOptions = {
  paginationMode: "current",
  pageLimit: 3,
  enableInfiniteScroll: true,
  timeoutMs: 30000,
  renderDelayMs: 1200,
  maxItems: 80,
};

// Mirrors the backend's validation limits.
export const LIMITS = {
  pageLimit: [1, 10],
  timeoutMs: [5000, 120000],
  renderDelayMs: [0, 10000],
  maxItems: [10, 250],
} as const;

const STORAGE_KEY = "scrapable:scrape-options";

const clamp = (value: unknown, [min, max]: readonly [number, number], fallback: number) =>
  typeof value === "number" && Number.isFinite(value) ? Math.min(max, Math.max(min, Math.round(value))) : fallback;

export function readStoredOptions(): ScrapeOptions {
  try {
    const raw = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "{}") as Partial<ScrapeOptions>;
    return {
      paginationMode: ["current", "next", "all"].includes(raw.paginationMode as string)
        ? (raw.paginationMode as PaginationMode)
        : DEFAULT_OPTIONS.paginationMode,
      pageLimit: clamp(raw.pageLimit, LIMITS.pageLimit, DEFAULT_OPTIONS.pageLimit),
      enableInfiniteScroll:
        typeof raw.enableInfiniteScroll === "boolean" ? raw.enableInfiniteScroll : DEFAULT_OPTIONS.enableInfiniteScroll,
      timeoutMs: clamp(raw.timeoutMs, LIMITS.timeoutMs, DEFAULT_OPTIONS.timeoutMs),
      renderDelayMs: clamp(raw.renderDelayMs, LIMITS.renderDelayMs, DEFAULT_OPTIONS.renderDelayMs),
      maxItems: clamp(raw.maxItems, LIMITS.maxItems, DEFAULT_OPTIONS.maxItems),
    };
  } catch {
    return DEFAULT_OPTIONS;
  }
}

/** Scrape options that persist between visits, so regular users don't re-pick them each time. */
export function useScrapeOptions() {
  const [options, setOptions] = useState<ScrapeOptions>(readStoredOptions);

  const update = useCallback((patch: Partial<ScrapeOptions>) => {
    setOptions((current) => {
      const next = { ...current, ...patch };
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Storage can be unavailable (private mode); options still work for this visit.
      }
      return next;
    });
  }, []);

  const reset = useCallback(() => update(DEFAULT_OPTIONS), [update]);

  return { options, update, reset };
}
