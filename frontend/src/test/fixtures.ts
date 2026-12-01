import { vi } from "vitest";

export const healthPayload = {
  service: "Scrapable API",
  status: "ok",
  version: "0.2.0",
  timestamp: "2026-12-01T00:00:00Z",
  browser: { browser: "chromium", installed: true },
  capacity: { max_concurrent_jobs: 2, running_jobs: 0, queued_jobs: 0 },
};

export const scrapeResultPayload = {
  url: "https://example.com/",
  final_url: "https://example.com/",
  title: "Example Domain",
  description: "An example page.",
  headings: ["Example Domain"],
  paragraphs: ["This domain is for use in illustrative examples in documents."],
  images: [],
  links: [{ href: "https://www.iana.org/domains/example", text: "More information" }],
  tables: [],
  meta: [{ key: "robots:status", value: "allowed" }],
  status_code: 200,
  robots: { url: "https://example.com/robots.txt", allowed: true, status: "not_found" },
  classification: {
    key: "general",
    label: "General website",
    confidence: 0.52,
    heuristic_score: 0,
    semantic_score: 0,
    rationale: ["No dominant signals."],
    alternatives: [],
  },
  pagination: {
    mode: "current",
    strategy: "single_page",
    page_limit: 3,
    pages_requested: 1,
    pages_scraped: 1,
    has_pagination: false,
    supports_infinite_scroll: false,
    next_url: null,
    stopped_reason: null,
    visited_urls: ["https://example.com/"],
    candidates: [],
    page_summaries: [],
  },
  scraped_at: "2026-12-01T00:00:00Z",
};

export function jobPayload(state: string, extra: Record<string, unknown> = {}) {
  return {
    job_id: "job-123",
    state,
    progress: state === "completed" ? 100 : 40,
    stage: state === "completed" ? "Scrape complete." : "Rendering page 1...",
    mode: "current",
    pages_completed: state === "completed" ? 1 : 0,
    pages_target: 1,
    error: null,
    result: null,
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
    ...extra,
  };
}

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Handler = (request: { method: string; path: string; body: unknown }) => Response | Promise<Response>;

/** Routes mocked fetch calls by "METHOD /path" and records every request. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: string[] = [];
  const spy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init?.method ?? "GET").toUpperCase();
    const path = url.pathname.replace(/^\/api/, "");
    const key = `${method} ${path}`;
    calls.push(key);
    const handler = routes[key];
    if (!handler) return json({ detail: `Unmocked ${key}` }, 404);
    return handler({ method, path, body: init?.body ? JSON.parse(String(init.body)) : undefined });
  });
  return { calls, spy };
}
