import { vi } from "vitest";

export const healthPayload = {
  service: "Scrapable API",
  status: "ok",
  version: "0.3.0",
  timestamp: "2026-12-01T00:00:00Z",
  browser: { browser: "chromium", installed: true },
  capacity: { maxConcurrentJobs: 2, runningJobs: 0, queuedJobs: 0 },
  features: { emailNotifications: false },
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

export const quotesDataset = {
  key: "list:div.quote",
  label: "Quote list",
  source: "detected",
  itemSelector: "div.quote",
  columns: [
    { key: "text", label: "Text", selector: "span.text", attribute: "text", multiple: false },
    { key: "author", label: "Author", selector: "small.author", attribute: "text", multiple: false },
    { key: "tag", label: "Tag", selector: "a.tag", attribute: "text", multiple: true },
  ],
  rows: [
    { text: "The world as we have created it", author: "Albert Einstein", tag: ["change", "world"] },
    { text: "It is our choices", author: "J.K. Rowling", tag: ["abilities"] },
  ],
  totalRows: 2,
  errors: [],
};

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
    datasets: [quotesDataset],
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

export const userPayload = {
  id: "user-1",
  email: "alice@example.com",
  name: "Alice",
  hasPassword: true,
  githubLinked: false,
  createdAt: "2026-12-01T00:00:00Z",
};

/** Routes every page needs: who's signed in, health, and the lists on the home page. */
export const baseRoutes = {
  "GET /auth/me": () => json({ user: userPayload, auth: "session" }),
  "GET /auth/providers": () => json({ password: true, registration: true, github: false }),
  "GET /system/health": () => json(healthPayload),
  "GET /results": () => json(resultListPayload([])),
  "GET /scrape/jobs": () => json({ items: [] }),
  "GET /recipes": () => json({ items: [] }),
  "GET /monitors": () => json({ items: [] }),
};

export function monitorPayload(overrides: Record<string, unknown> = {}) {
  return {
    id: "monitor-1",
    name: "Book prices",
    url: "https://books.toscrape.com/",
    recipeId: null,
    recipeName: null,
    paginationMode: "current",
    pageLimit: 3,
    enableInfiniteScroll: true,
    intervalMinutes: 1440,
    enabled: true,
    keyField: null,
    datasetKey: "list:article.product_pod",
    notifyOn: "changes",
    webhookUrl: "https://hooks.slack.com/services/T/B/X",
    email: null,
    nextRunAt: new Date(Date.now() + 3600_000).toISOString(),
    lastRunAt: new Date(Date.now() - 600_000).toISOString(),
    lastChangeAt: new Date(Date.now() - 600_000).toISOString(),
    lastStatus: "changed",
    consecutiveFailures: 0,
    createdAt: "2026-12-01T00:00:00Z",
    updatedAt: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}

export const changedRun = {
  id: "run-2",
  monitorId: "monitor-1",
  jobId: "job-2",
  resultId: "result-2",
  status: "changed",
  startedAt: new Date(Date.now() - 600_000).toISOString(),
  finishedAt: new Date(Date.now() - 590_000).toISOString(),
  summary: { added: 1, removed: 0, changed: 1, total: 20 },
  diff: {
    datasetLabel: "Product list",
    keyField: "link",
    columns: [
      { key: "title", label: "Title", selector: "h3 a", attribute: "text", multiple: false },
      { key: "link", label: "Link", selector: "h3 a", attribute: "href", multiple: false },
      { key: "price", label: "Price", selector: ".price_color", attribute: "text", multiple: false },
    ],
    added: [{ title: "Chai", link: "https://books.toscrape.com/chai", price: "£5" }],
    removed: [],
    changed: [
      {
        key: "https://books.toscrape.com/tea",
        row: { title: "Tea", link: "https://books.toscrape.com/tea", price: "£3.50" },
        fields: [{ field: "price", label: "Price", before: "£3", after: "£3.50" }],
      },
    ],
  },
  note: null,
  error: null,
  notificationStatus: "sent",
  notificationError: null,
};

export const baselineRun = {
  ...changedRun,
  id: "run-1",
  status: "first",
  resultId: "result-1",
  startedAt: new Date(Date.now() - 86_400_000).toISOString(),
  summary: { added: 0, removed: 0, changed: 0, total: 20 },
  diff: null,
  note: "First check: this is the baseline future checks are compared against.",
  notificationStatus: "skipped",
};


export function recipePayload(overrides: Record<string, unknown> = {}) {
  return {
    id: "recipe-1",
    name: "Quotes",
    description: "",
    site: "example.com",
    itemSelector: "div.quote",
    fields: [{ name: "Text", selector: "span.text", attribute: "text", multiple: false }],
    createdAt: "2026-12-01T00:00:00Z",
    updatedAt: "2026-12-01T00:00:00Z",
    ...overrides,
  };
}
