import { vi } from "vitest";

export const healthPayload = {
  service: "Scrapable API",
  status: "ok",
  version: "0.3.0",
  timestamp: "2026-12-01T00:00:00Z",
  browser: { browser: "chromium", installed: true },
  capacity: { maxConcurrentJobs: 2, runningJobs: 0, queuedJobs: 0 },
};

export const scrapeResultPayload = {
  url: "https://example.com/",
  finalUrl: "https://example.com/",
  title: "Example Domain",
  description: "An example page.",
  headings: ["Example Domain"],
  paragraphs: ["This domain is for use in illustrative examples in documents."],
  images: [],
  links: [{ href: "https://www.iana.org/domains/example", text: "More information" }],
  tables: [],
  meta: [{ key: "robots:status", value: "allowed" }],
  statusCode: 200,
  robots: { url: "https://example.com/robots.txt", allowed: true, status: "not_found" },
  classification: {
    key: "general",
    label: "General website",
    confidence: 0.52,
    heuristicScore: 0,
    semanticScore: 0,
    rationale: ["No dominant signals."],
    alternatives: [],
  },
  pagination: {
    mode: "current",
    strategy: "single_page",
    pageLimit: 3,
    pagesRequested: 1,
    pagesScraped: 1,
    hasPagination: false,
    supportsInfiniteScroll: false,
    nextUrl: null,
    stoppedReason: null,
    visitedUrls: ["https://example.com/"],
    candidates: [],
    pageSummaries: [],
  },
  scrapedAt: "2026-12-01T00:00:00Z",
};

export function jobPayload(state: string, extra: Record<string, unknown> = {}) {
  return {
    jobId: "job-123",
    url: "https://example.com/",
    state,
    progress: state === "completed" ? 100 : 40,
    stage: state === "completed" ? "Scrape complete." : "Rendering page 1...",
    mode: "current",
    pagesCompleted: state === "completed" ? 1 : 0,
    pagesTarget: 1,
    error: null,
    resultId: state === "completed" ? "result-1" : null,
    result: null,
    createdAt: "2026-12-01T00:00:00Z",
    startedAt: null,
    finishedAt: null,
    updatedAt: "2026-12-01T00:00:00Z",
    ...extra,
  };
}

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Handler = (request: {
  method: string;
  path: string;
  query: URLSearchParams;
  body: unknown;
}) => Response | Promise<Response>;

/** Routes mocked fetch calls by "METHOD /path" and records every request. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: string[] = [];
  const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init?.method ?? "GET").toUpperCase();
    const path = url.pathname.replace(/^\/api/, "");
    const key = `${method} ${path}`;
    calls.push(url.search ? `${key}${url.search}` : key);
    const handler = routes[key];
    if (!handler) return json({ detail: `Unmocked ${key}` }, 404);
    return handler({
      method,
      path,
      query: url.searchParams,
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
    });
  });
  return { calls, spy };
}

export const storedResultPayload = {
  id: "result-1",
  jobId: "job-123",
  createdAt: "2026-12-01T00:00:00Z",
  result: {
    ...scrapeResultPayload,
    links: [
      { href: "https://example.com/about", text: "About us" },
      { href: "https://www.iana.org/domains/example", text: "More information" },
    ],
    tables: [{ caption: "Prices", rows: [["Item", "Price"], ["Tea", "-3.50"]] }],
  },
};

export function summaryPayload(overrides: Record<string, unknown> = {}) {
  return {
    id: "result-1",
    jobId: "job-123",
    url: "https://example.com/",
    finalUrl: "https://example.com/",
    title: "Example Domain",
    description: "",
    categoryKey: "general",
    categoryLabel: "General website",
    statusCode: 200,
    pagesScraped: 1,
    createdAt: new Date().toISOString(),
    ...overrides,
  };
}

export function resultListPayload(items: unknown[] = [summaryPayload()], extra: Record<string, unknown> = {}) {
  return {
    items,
    nextCursor: null,
    total: items.length,
    categories: [{ key: "general", label: "General website", count: items.length }],
    ...extra,
  };
}

/** Routes every page needs: health, the recent list and the in-progress list. */
export const baseRoutes = {
  "GET /system/health": () => json(healthPayload),
  "GET /results": () => json(resultListPayload([])),
  "GET /scrape/jobs": () => json({ items: [] }),
};
