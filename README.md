# Scrapable

Scrapable renders any public web page in a real headless browser, classifies what kind of site it is,
follows pagination and infinite scroll, and turns the result into structured data.

- `frontend/` - React + Vite + Tailwind single-page app
- `backend/` - FastAPI service that drives Playwright (Chromium)
- `scripts/` - cross-platform Node helpers used by the npm scripts

## Prerequisites

- Node.js 22+ and npm 10+
- Python 3.12+ (set `SCRAPABLE_PYTHON` if it is not on your `PATH` as `py -3.12`, `python3.12` or `python3`)

## First-time setup

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
npm install                   # frontend + workspace tooling
npm run setup:backend         # creates backend/.venv and installs Python deps
npm run setup:playwright      # downloads Chromium for Playwright (add -- --with-deps on Linux)
```

## Run

```bash
npm run dev
```

| Service | URL |
| --- | --- |
| Frontend | http://127.0.0.1:5173 |
| API | http://127.0.0.1:8000/api |
| API docs (OpenAPI) | http://127.0.0.1:8000/docs |
| Health | http://127.0.0.1:8000/api/system/health |

`npm run dev:frontend` and `npm run dev:backend` start each side on its own.

## Quality checks

| Command | What it does |
| --- | --- |
| `npm run check` | Everything below, then a production build |
| `npm run lint` | ESLint (frontend) + Ruff lint and format check (backend) |
| `npm run typecheck` | `tsc` in strict mode + mypy |
| `npm test` | Vitest (frontend) + pytest (backend) |
| `npm run test:backend -- -m "not browser"` | Backend tests without launching Chromium |
| `npm run format` | Auto-fix and format backend code |

Backend browser tests run against a local fixture site in `backend/tests/fixtures/site` and are skipped
automatically if Chromium is not installed.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/scrape/jobs` | Queue a scrape. Returns `202` with the job and a `Location` header. |
| `GET` | `/api/scrape/jobs/{id}` | Job status, progress and, when complete, the result. |
| `POST` | `/api/scrape/jobs/{id}/cancel` | Cancel a queued or running job. |
| `GET` | `/api/system/health` | Service status, browser availability and capacity. |

## Safety model

Scrapable fetches arbitrary URLs on behalf of users, so the backend treats every URL as untrusted:

- **Network guard (SSRF):** targets, every redirect hop, robots.txt and every sub-request made by the page
  must resolve only to public IP addresses. Loopback, private, link-local, CGNAT and metadata addresses
  are refused. The guard fetches requests itself with redirects disabled so redirect chains cannot slip
  past it. Images, media and fonts are never downloaded. For local testing only, set
  `SCRAPABLE_ALLOW_PRIVATE_NETWORKS=true`.
- **robots.txt (RFC 9309):** rules are evaluated for the `ScrapableBot` token. 4xx means allowed;
  429, 5xx and network failures mean disallowed. Results are cached per origin, and `Crawl-delay` is
  honoured between pages (capped by `SCRAPABLE_MAX_CRAWL_DELAY`).
- **Capacity:** a fixed worker pool (`SCRAPABLE_MAX_CONCURRENT_JOBS`) runs the browsers. There are caps on
  queued jobs and on active jobs per client, plus a per-client rate limit on job creation.
- **Errors:** only messages written for users are returned. Unexpected failures are logged
  server-side and reported with a short reference id.

Known limitation: the guard resolves DNS before Chromium does, so a DNS-rebinding attacker with a very
short TTL could still race it. Running the browser behind an egress proxy that enforces the same rules
closes this gap, and that is planned for the deployment milestone.

See `.env.example` for every setting.
