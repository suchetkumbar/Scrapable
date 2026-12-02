# Deploying Scrapable to Fly.io

Scrapable ships as one Docker image. On Fly it runs as two process groups from that image:

- **app**: the API, which also serves the built frontend. Scales to zero when idle.
- **worker**: scrapes, runs monitors and sends alerts. Always on, with enough memory for Chromium.

Both use a Fly Postgres database. Migrations run once per deploy as a release command.

## 1. One-time setup

1. Install `flyctl` and sign in:

   ```bash
   fly auth login
   ```

2. Pick an app name, then update `fly.toml`: `app`, and the two URLs under `[env]`
   (`SCRAPABLE_PUBLIC_URL`, `SCRAPABLE_ALLOWED_ORIGINS`) to `https://<your-app>.fly.dev`.
   Change `primary_region` if you like (`fly platform regions` lists them).

3. Create the app and a Postgres database, and connect them:

   ```bash
   fly apps create <your-app>
   fly postgres create --name <your-app>-db --region lhr
   fly postgres attach <your-app>-db --app <your-app>
   ```

   `attach` stores `DATABASE_URL` as a secret. Scrapable converts the `postgres://` URL it provides
   to the async driver automatically.

4. Optional secrets, all of which can be added later:

   ```bash
   # Error tracking
   fly secrets set SCRAPABLE_SENTRY_DSN="https://...@sentry.io/..."
   # "Continue with GitHub": create an OAuth app with the callback URL
   #   https://<your-app>.fly.dev/api/auth/github/callback
   fly secrets set SCRAPABLE_GITHUB_CLIENT_ID="..." SCRAPABLE_GITHUB_CLIENT_SECRET="..."
   # Email alerts
   fly secrets set SCRAPABLE_SMTP_HOST="smtp.example.com" SCRAPABLE_SMTP_USERNAME="..." \
     SCRAPABLE_SMTP_PASSWORD="..." SCRAPABLE_SMTP_FROM="Scrapable <alerts@example.com>"
   ```

## 2. Deploy

```bash
fly deploy
fly scale count app=1 worker=1
```

The release command (`alembic upgrade head`) runs before new machines start, so a failed migration
stops the deploy instead of serving a broken app.

## 3. Check it

```bash
fly status
fly logs                 # JSON lines; each request's X-Request-ID appears as request_id
curl https://<your-app>.fly.dev/api/system/health
```

Open `https://<your-app>.fly.dev`, create your account, and run a scrape. If it's just for you, turn
sign-ups off afterwards:

```bash
fly secrets set SCRAPABLE_ALLOW_REGISTRATION=false
```

## Day to day

| Task | Command |
| --- | --- |
| Ship a change | `fly deploy` |
| More scraping capacity | `fly scale count worker=2` (jobs are claimed safely across workers) or raise `SCRAPABLE_MAX_CONCURRENT_JOBS` |
| Bigger worker machines | `fly scale memory 4096 --process-group worker` |
| Database shell | `fly postgres connect --app <your-app>-db` |
| Roll back | `fly releases` then `fly deploy --image <previous-image>` |

## Notes

- **Live progress across machines.** The worker and the API run on different machines, so progress
  streams re-read the database every second instead of being woken in-process. That's built in and
  needs no setup.
- **Cold starts.** With `min_machines_running = 0` the app machine stops when idle and starts on the
  next request in a second or two. Set it to `1` to keep it warm. The worker always runs, so monitors
  keep their schedule either way.
- **Being blocked.** Some sites block datacenter IP ranges. Those scrapes fail with a clear
  "Access was blocked by the target website" message rather than bad data.
- **Other hosts.** The image runs anywhere containers do. Start the default command for the API,
  run `python -m backend.app.worker` for the worker, set `DATABASE_URL`, and run
  `python -m alembic -c backend/alembic.ini upgrade head` on each release (or set
  `SCRAPABLE_AUTO_MIGRATE=true` on a single API instance).
