# Scrapable

**Turn any web page into a table you can watch.** Scrapable opens pages in a real browser, finds the
repeated items on them, lets you save exactly what to extract, and tells you when it changes.

![Scrapable's landing page: a book listing with its titles and prices highlighted, beside the table extracted from it](docs/screenshots/landing.png)

## What it does

- **Scrapes like a person would.** Pages render in headless Chromium, so JavaScript-heavy sites work.
  Pagination (next links, numbered pages, infinite scroll) is followed up to a limit you choose, and
  robots.txt and crawl delays are respected.
- **Finds the data automatically.** Repeated items such as product cards, quotes and listings are
  detected along with their fields. Embedded schema.org data becomes tables too. Each page is also
  classified (shop, blog, docs, jobs...) with the signals behind the decision.
- **Recipes for exact control.** Choose the items and fields with CSS selectors, test on a live page,
  and save. A detected list becomes a recipe in one click.
- **Monitors.** Re-check a page on a schedule and see what changed: rows added, removed, and edited
  values with before and after. Alerts go to Slack, Discord, any webhook, or email.
- **Accounts and an API.** Every account has its own data. The REST API behind the app is open to
  scripts through API keys, with interactive docs at `/docs`.
- **Exports.** CSV, JSON or Markdown, for a whole page or a single table.

| Result with detected data | Monitor timeline |
| --- | --- |
| ![A result page showing the Data tab with 40 books detected across 2 pages](docs/screenshots/result-data.png) | ![A monitor's checks, with the changes between two checks expanded](docs/screenshots/monitor.png) |

| Recipe editor with a live test | Dark mode |
| --- | --- |
| ![The recipe editor matching books on a test page](docs/screenshots/recipe.png) | ![A quotes result page in dark mode](docs/screenshots/result-dark.png) |

## Architecture

```mermaid
flowchart LR
    Browser["Browser (React app)"] -- "REST + Server-Sent Events" --> API["FastAPI API"]
    Scripts["Scripts (API keys)"] -- REST --> API
    API -- "jobs, results, recipes, monitors" --> DB[("Postgres / SQLite")]
    Worker["Scrape worker"] -- "claim jobs, write progress" --> DB
    Worker --> Chromium["Chromium (Playwright)"]
    Chromium -- "every request" --> Egress["Egress proxy: public IPs only"]
    Worker -- "robots.txt, alerts" --> Egress
    Egress --> Web(("The web"))
```

- **The database is the queue.** Creating a scrape inserts a row; workers claim jobs with a
  conditional `UPDATE`, so any number of workers can run without double-processing. Running jobs hold
  a lease renewed by a heartbeat, so a crashed worker's jobs are picked up again.
- **The worker runs on its own event loop.** It sits in a thread of the API process during
  development, or as a separate process or container in production, with no code change.
- **One browser, isolated contexts.** A single Chromium serves many scrapes, each in its own
  context. It's relaunched after a crash and recycled periodically.
- **Live progress** streams over Server-Sent Events. An in-process worker wakes the stream instantly;
  across processes the stream re-reads the database every second.
- **Monitors** are scheduled by the same workers. Each check stores a snapshot of the table it
  watched and a diff against the previous one.
- **Typed end to end.** The frontend's TypeScript types are generated from the API's OpenAPI schema,
  and CI fails if they drift.

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Playwright, Postgres or SQLite ·
React 18, TypeScript, Vite, TanStack Query, Tailwind, Radix · pytest, Vitest, Ruff, mypy, ESLint ·
Docker, GitHub Actions, Fly.io.

## Run it

### With Docker

```bash
docker compose up --build
```

Open http://localhost:8000 and create an account. Compose runs Postgres, the API (which also serves
the app) and a separate scrape worker.

### For development

Requirements: Node.js 22+, Python 3.12+.

```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
npm install
npm run setup:backend           # creates backend/.venv
npm run setup:playwright        # downloads Chromium (add -- --with-deps on Linux)
npm run dev
```

| Service | URL |
| --- | --- |
| App (Vite, hot reload) | http://127.0.0.1:5173 |
| API | http://127.0.0.1:8000/api |
| API reference | http://127.0.0.1:5173/docs |

Development uses SQLite at `backend/data/scrapable.db`. **The first account created on a server
takes ownership of any data that existed before accounts were added.**

## Quality checks

| Command | What it does |
| --- | --- |
| `npm run check` | Everything below, then a production build |
| `npm run lint` | ESLint + Ruff (lint and format) |
| `npm run typecheck` | `tsc --strict` + mypy |
| `npm test` | Vitest + pytest (including real-browser tests against a local fixture site) |
| `npm run api:check` | Fails if the generated API types are out of date (`npm run api:types` fixes it) |

Backend tests run on SQLite by default. To run them on Postgres:
`SCRAPABLE_TEST_DATABASE_URL=postgresql+asyncpg://user@host:5432/postgres npm run test:backend`.
Each test gets its own database cloned from a migrated template. CI runs both, builds the Docker
image, and smoke-tests it.

### Changing the database schema

Edit `backend/app/db/models.py`, then generate and review a migration:

```bash
backend/.venv/Scripts/python -m alembic -c backend/alembic.ini revision --autogenerate -m "describe it"
```

(`backend/.venv/bin/python` on macOS and Linux.) `test_migrations_match_models` fails if models and
migrations disagree.

## Deploy

See **[docs/DEPLOY.md](docs/DEPLOY.md)** for Fly.io: one image, separate `app` and `worker` process
groups, managed Postgres, and migrations as a release step. The same image runs anywhere Docker does.

## Security

Scrapable fetches URLs that users choose, so it treats every URL as hostile.

- **No requests to private networks (SSRF).** Targets, every redirect hop, robots.txt, every
  sub-request a page makes, and webhook addresses must resolve only to public IPs. All outbound
  traffic goes through a local egress proxy that resolves each name once, refuses private,
  loopback, link-local and cloud-metadata addresses, and connects to exactly the address it checked.
  That closes the DNS-rebinding gap between checking a name and connecting to it.
- **Recipes run no code.** They are only CSS selectors and attribute names.
- **Accounts.** Passwords are hashed with scrypt. Session tokens and API keys are random 256-bit
  secrets, and only their SHA-256 is stored. Cookies are HttpOnly, SameSite=Lax and Secure in
  production. Cookie-authenticated writes need an `X-Requested-With` header, which blocks cross-site
  request forgery. Sign-in attempts are throttled, and unknown emails and wrong passwords are
  indistinguishable. Other people's data returns 404.
- **Fair use.** robots.txt (RFC 9309) and `Crawl-delay` are honoured. Every account has rate limits,
  a daily scrape quota, and concurrency caps.
- **Headers.** The app ships a strict Content-Security-Policy, `X-Frame-Options: DENY`, nosniff,
  and HSTS when served over HTTPS. Errors returned to users never include internals; each response
  carries an `X-Request-ID` that ties it to the server logs.

## API

Create a key under **Account > API keys**, then:

```bash
curl -X POST http://127.0.0.1:5173/api/scrape/jobs \
  -H "Authorization: Bearer sk_scr_..." \
  -H "Content-Type: application/json" \
  -d '{"url": "https://books.toscrape.com/", "paginationMode": "all", "pageLimit": 2}'
```

| Area | Endpoints |
| --- | --- |
| Scraping | `POST /api/scrape/jobs`, `GET /api/scrape/jobs`, `GET /api/scrape/jobs/{id}`, `GET /api/scrape/jobs/{id}/events` (SSE), `POST /api/scrape/jobs/{id}/cancel` |
| Results | `GET /api/results` (search, filters, cursor pagination), `GET` and `DELETE /api/results/{id}` |
| Recipes | `GET` and `POST /api/recipes`, `GET`, `PUT` and `DELETE /api/recipes/{id}`, `GET /api/recipes/templates` |
| Monitors | `GET` and `POST /api/monitors`, `GET`, `PUT` and `DELETE /api/monitors/{id}`, `POST /api/monitors/{id}/run`, `GET /api/monitors/{id}/runs`, `POST /api/monitors/{id}/test-notification` |
| Accounts | `POST /api/auth/register`, `/login`, `/logout`, `GET /api/auth/me`, `PATCH` and `DELETE /api/account`, `POST /api/account/password`, API keys under `/api/account/api-keys`, `GET /api/account/usage` |
| System | `GET /api/system/health` (no sign-in needed) |

The full, interactive reference is at `/docs`.

## Configuration

Every setting is an environment variable, listed with defaults and comments in
[`.env.example`](.env.example). The ones that matter most in production:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Postgres connection (`postgres://...` URLs are converted to the async driver) |
| `SCRAPABLE_PUBLIC_URL` | Where people open the app; used in alert links and the GitHub callback |
| `SCRAPABLE_COOKIE_SECURE` | `true` when served over HTTPS |
| `SCRAPABLE_RUN_WORKER` | `false` when the worker runs as its own process |
| `SCRAPABLE_ALLOW_REGISTRATION` | Turn sign-ups off once your account exists |
| `SCRAPABLE_GITHUB_CLIENT_ID` / `_SECRET` | Optional "Continue with GitHub" |
| `SCRAPABLE_SMTP_*` | Optional email alerts |
| `SCRAPABLE_SENTRY_DSN` | Optional error tracking |

## Project layout

```
backend/
  app/
    api/routes/     HTTP endpoints (scrape, results, recipes, monitors, auth, account, system)
    db/             SQLAlchemy models and engine setup
    repositories/   Database queries, including the job queue and monitor scheduling
    services/       Scraper, extraction, diffing, worker, egress proxy, notifications, auth
    worker.py       Standalone worker entry point
  migrations/       Alembic migrations
  tests/            pytest suite and a fixture website for browser tests
frontend/src/
  pages/            One file per screen
  components/       UI building blocks
  lib/api/          API client and generated types
shared/openapi.json The API contract the frontend types are generated from
scripts/            Cross-platform dev scripts used by npm
```
