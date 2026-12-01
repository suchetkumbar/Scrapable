# Scrapable

Scrapable renders any public web page in a real headless browser, classifies what kind of site it is,
follows pagination and infinite scroll, and turns the result into structured data:

- **Automatic lists.** It finds repeated items on a page (quotes, product cards, listings), works out
  their fields, and returns them as a table. Navigation menus are kept out of the way.
- **Recipes.** You choose exactly what to extract with CSS selectors: one row per item, one column per
  field. Save a recipe for a site and every scrape of it returns the same table. A detected list can
  become a recipe in one click.
- **Embedded data.** schema.org JSON-LD (products, articles, jobs, events) is grouped by type and
  flattened into tables.
- **Accounts and an API.** Everyone has their own scrapes, recipes and monitors. Sign in with email
  and password, or with GitHub. Scripts use API keys against the same REST API the app uses.
- **Monitors.** A page is re-scraped on a schedule and compared with the previous check: rows added,
  removed and changed, with before and after values. Alerts go to a webhook (Slack and Discord
  formatted) or by email.

- `frontend/` - React + Vite + Tailwind app: scrape, follow live progress, browse and export results, history
- `backend/` - FastAPI API, a Playwright scrape worker, SQLAlchemy models and Alembic migrations
- `shared/` - the OpenAPI contract the frontend's TypeScript types are generated from
- `scripts/` - cross-platform Node helpers used by the npm scripts

## Architecture

```
 Browser ──HTTP──▶ FastAPI ──insert job──▶ Database (jobs + results) ◀──claim / progress── Scrape worker
    ▲                 │                         ▲                                            │
    └──SSE progress───┘◀──────── re-reads ──────┘                       Playwright (one browser,
                                                                        one context per scrape)
```

- **The database is the queue.** `POST /api/scrape/jobs` inserts a row. Workers claim the oldest queued
  job with a conditional `UPDATE`, so several workers never take the same job.
- **Leases make work crash-safe.** A running job's lease is renewed by a heartbeat. If a worker dies,
  the lease expires and the job is queued again; after `SCRAPABLE_JOB_MAX_ATTEMPTS` it fails. A
  graceful shutdown puts running jobs straight back in the queue.
- **The worker has its own event loop.** By default it runs in a background thread of the API process.
  It can also run as a separate process (`npm run dev:worker` with `SCRAPABLE_RUN_WORKER=false`), and
  nothing else changes. A separate loop also lets Playwright run under `uvicorn --reload` on Windows.
- **One browser, many contexts.** A single Chromium instance is reused. Each scrape gets an isolated
  context. The browser is relaunched if it crashes and recycled every `SCRAPABLE_BROWSER_RECYCLE_AFTER`
  scrapes.
- **Live progress over Server-Sent Events.** `GET /api/scrape/jobs/{id}/events` streams status
  updates. An in-process worker wakes the stream instantly; otherwise it re-reads the database every
  second. The frontend falls back to polling if the stream fails.
- **Monitors run on the same machinery.** The worker's maintenance loop starts due monitors. Each
  monitor's next run is claimed with a conditional update, so several workers never double-run it, and
  a monitor whose previous check is still running is skipped. A finished check stores a snapshot of
  the table it watched, compares it with the previous snapshot (matching rows by a key column,
  preferring links), and sends any alert. Monitor results stay out of the main history; each monitor
  keeps its newest 50.
- **Typed end to end.** The API speaks camelCase JSON. `npm run api:types` exports the OpenAPI schema
  and generates the frontend's TypeScript types, and `npm run check` fails if they drift.

## Accounts

Sign up at `/signup`. **The first account created on a server takes ownership of any data that
existed before accounts were added.** After that, each account only ever sees its own data;
someone else's resources return 404 rather than 403, so their existence isn't revealed.

| Page | What it's for |
| --- | --- |
| `/login`, `/signup` | Email and password, plus "Continue with GitHub" when it's configured. |
| `/account` | Profile, usage against quotas, API keys, password, and account deletion. |

### Using the API

Create a key under **Account > API keys** (it's shown once), then:

```bash
curl -X POST http://127.0.0.1:5173/api/scrape/jobs   -H "Authorization: Bearer sk_scr_..."   -H "Content-Type: application/json"   -d '{"url": "https://books.toscrape.com/", "paginationMode": "all", "pageLimit": 2}'
```

The interactive reference is at `/docs`. Choose **Authorize** there and paste a key to try requests.

## Using the app

| Page | What it's for |
| --- | --- |
| `/` | Paste an address, choose how many pages to follow, and scrape. Your options are remembered. Below the form are scrapes still in progress and your most recent results. |
| `/jobs/:id` | Live progress for one scrape. Leaving the page doesn't stop the scrape; when it finishes you're taken to the result. |
| `/r/:id` | A result, at a link you can share. Tabs cover the overview, text, links, images, tables, metadata and raw JSON, each with search. Export it as JSON, Markdown or CSV. |
| `/history` | Every result, with search, filters by kind of site, and delete. The search lives in the URL, so it can be shared. |
| `/monitors` | Scheduled checks. Each monitor has a timeline of checks showing what changed, plus Check now, pause and a test alert. "Monitor this page" on any result creates one. |
| `/recipes` | Saved recipes, plus templates to start from. The editor can test a recipe on a page without adding it to your history. |

On a result, the **Data** tab lists every table Scrapable found. Each one can be searched, downloaded as
CSV or JSON, or saved as a recipe. When you paste an address for a site that has a saved recipe, the
scrape form suggests it.

History is shared by everyone using one Scrapable server until accounts arrive.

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
| `npm run api:types` | Regenerate `shared/openapi.json` and the frontend API types |
| `npm run db:migrate` | Apply database migrations (also done automatically at startup) |
| `npm run dev:worker` | Run a scrape worker as its own process |

### Changing the database schema

1. Edit the models in `backend/app/db/models.py`.
2. Generate a migration:
   `backend/.venv/Scripts/python -m alembic -c backend/alembic.ini revision --autogenerate -m "describe it"`
   (`backend/.venv/bin/python` on macOS/Linux).
3. Review the file in `backend/migrations/versions/`. `test_migrations_match_models` fails if the
   models and migrations disagree.

Backend browser tests run against a local fixture site in `backend/tests/fixtures/site` and are skipped
automatically if Chromium is not installed.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/scrape/jobs` | Queue a scrape. Returns `202` with the job and a `Location` header. |
| `GET` | `/api/scrape/jobs/{id}` | Job status and progress, including the result once complete. |
| `POST` | `/api/scrape/jobs/{id}/cancel` | Cancel a queued or running job. |
| `GET` | `/api/scrape/jobs/{id}/events` | Server-Sent Events: `status` events, then `end`. |
| `GET` | `/api/scrape/jobs` | Jobs that are queued or running, newest first. |
| `GET` | `/api/results` | History: search (`q`), `category` filter, cursor pagination, category counts. |
| `GET` | `/api/results/{id}` | A stored result (stays available after the job finishes). |
| `DELETE` | `/api/results/{id}` | Delete a result and the job that produced it. |
| `GET` `POST` | `/api/recipes` | List or create saved recipes. |
| `GET` `PUT` `DELETE` | `/api/recipes/{id}` | Read, replace or delete a recipe. |
| `GET` | `/api/recipes/templates` | Built-in starting points. |
| `GET` `POST` | `/api/monitors` | List or create monitors. |
| `GET` `PUT` `DELETE` | `/api/monitors/{id}` | Read, replace or delete a monitor (and its check history). |
| `POST` | `/api/monitors/{id}/run` | Check now. `409` while a check is already running. |
| `GET` | `/api/monitors/{id}/runs` | Checks, newest first, with summaries and changes (cursor pagination). |
| `POST` | `/api/monitors/{id}/test-notification` | Send a test alert to the monitor's webhook and email. |

Scrape requests accept `recipeId` (a saved recipe, copied into the job so later edits don't change
past results) or an inline `recipe`, plus `detectLists` and `preview` (a test run kept out of
history and deleted after a day). Every result has a `datasets` array.
| `GET` | `/api/system/health` | Service status, browser availability and capacity (no sign-in needed). |
| `POST` | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Session sign-up, sign-in and sign-out (sets an HttpOnly cookie). |
| `GET` | `/api/auth/me`, `/api/auth/providers` | The signed-in account; which sign-in methods are available. |
| `PATCH` `DELETE` | `/api/account` | Update the profile; delete the account and all of its data. |
| `POST` | `/api/account/password` | Change the password (signs out other sessions). |
| `GET` `POST` `DELETE` | `/api/account/api-keys` | List, create (browser sessions only) and revoke API keys. |
| `GET` | `/api/account/usage` | Usage against the account's quotas. |

Every other endpoint needs a session cookie or an API key.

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
- **Capacity:** each worker runs at most `SCRAPABLE_MAX_CONCURRENT_JOBS` scrapes at once. There are caps
  on queued jobs and on active jobs per client, plus a per-client rate limit on job creation.
- **Accounts:** passwords are hashed with scrypt. Session tokens and API keys are random 256-bit
  secrets, and only their SHA-256 is stored, so a copy of the database can't be used to sign in.
  Cookies are HttpOnly and SameSite=Lax (and Secure with `SCRAPABLE_COOKIE_SECURE=true`).
  Cookie-authenticated writes must send `X-Requested-With: scrapable`, which blocks cross-site
  request forgery. Sign-in attempts are throttled, wrong-password and unknown-email errors are
  identical (and take the same time), and a password change signs out every other session. API keys
  can't create more keys.
- **Quotas:** each account has a daily scrape quota (monitor checks and recipe tests don't count)
  and caps on recipes and monitors. Rate limits and concurrent-scrape limits apply per account.
- **Alerts can't be aimed inward.** Webhook addresses go through the same network guard as scrape
  targets, both when saved and when sent, and redirects aren't followed.
- **Failing monitors back off.** You get one alert after three failed checks in a row, and the
  monitor pauses itself after ten (`SCRAPABLE_MONITOR_MAX_FAILURES`).
- **Recipes run no code.** A recipe is only CSS selectors and attribute names. An invalid selector is
  reported on its dataset instead of failing the scrape.
- **Errors:** only messages written for users are returned. Unexpected failures are logged
  server-side and reported with a short reference id.

Known limitation: the guard resolves DNS before Chromium does, so a DNS-rebinding attacker with a very
short TTL could still race it. Running the browser behind an egress proxy that enforces the same rules
closes this gap, and that is planned for the deployment milestone.

See `.env.example` for every setting.
