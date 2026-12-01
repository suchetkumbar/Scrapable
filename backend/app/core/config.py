from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 "
    "ScrapableBot/0.2"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            str(ROOT_DIR / ".env"),
            str(ROOT_DIR / ".env.local"),
            str(ROOT_DIR / "backend" / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Scrapable API"
    app_version: str = "0.7.0"
    api_prefix: str = "/api"
    log_level: str = Field(default="INFO", alias="SCRAPABLE_LOG_LEVEL")
    backend_host: str = Field(default="127.0.0.1", alias="SCRAPABLE_BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="SCRAPABLE_BACKEND_PORT")
    allowed_origins_raw: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173",
        alias="SCRAPABLE_ALLOWED_ORIGINS",
    )
    playwright_browser: str = Field(
        default="chromium",
        alias="SCRAPABLE_PLAYWRIGHT_BROWSER",
    )

    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{(ROOT_DIR / 'backend' / 'data' / 'scrapable.db').as_posix()}",
        alias="SCRAPABLE_DATABASE_URL",
    )
    auto_migrate: bool = Field(default=True, alias="SCRAPABLE_AUTO_MIGRATE")
    # Run the scrape worker inside the API process. Disable when running workers separately.
    run_worker: bool = Field(default=True, alias="SCRAPABLE_RUN_WORKER")

    # Identity the scraper presents to target sites and robots.txt.
    user_agent: str = Field(default=DEFAULT_USER_AGENT, alias="SCRAPABLE_USER_AGENT")
    robots_user_agent: str = Field(default="ScrapableBot", alias="SCRAPABLE_ROBOTS_USER_AGENT")
    robots_cache_ttl_seconds: int = Field(default=600, ge=0, alias="SCRAPABLE_ROBOTS_CACHE_TTL")
    max_crawl_delay_seconds: float = Field(default=10.0, ge=0, alias="SCRAPABLE_MAX_CRAWL_DELAY")

    # Accounts.
    allow_registration: bool = Field(default=True, alias="SCRAPABLE_ALLOW_REGISTRATION")
    session_days: int = Field(default=30, ge=1, le=365, alias="SCRAPABLE_SESSION_DAYS")
    # Set true when the app is served over HTTPS so the session cookie is never sent in clear text.
    cookie_secure: bool = Field(default=False, alias="SCRAPABLE_COOKIE_SECURE")
    login_attempts_per_15_minutes: int = Field(default=10, ge=1, alias="SCRAPABLE_LOGIN_ATTEMPTS")
    github_client_id: str | None = Field(default=None, alias="SCRAPABLE_GITHUB_CLIENT_ID")
    github_client_secret: SecretStr | None = Field(default=None, alias="SCRAPABLE_GITHUB_CLIENT_SECRET")

    # Per-account quotas.
    daily_scrape_quota: int = Field(default=500, ge=1, alias="SCRAPABLE_DAILY_SCRAPE_QUOTA")
    max_recipes_per_user: int = Field(default=200, ge=1, alias="SCRAPABLE_MAX_RECIPES")

    # Where people open the app; used for links in notifications.
    public_url: str = Field(default="http://127.0.0.1:5173", alias="SCRAPABLE_PUBLIC_URL")

    # Monitors.
    monitor_min_interval_minutes: int = Field(default=5, ge=1, alias="SCRAPABLE_MONITOR_MIN_INTERVAL")
    max_monitors: int = Field(default=100, ge=1, alias="SCRAPABLE_MAX_MONITORS")  # per account
    monitor_max_failures: int = Field(default=10, ge=1, alias="SCRAPABLE_MONITOR_MAX_FAILURES")
    monitor_results_kept: int = Field(default=50, ge=1, alias="SCRAPABLE_MONITOR_RESULTS_KEPT")

    # Email notifications (optional). Leave SCRAPABLE_SMTP_HOST empty to turn email off.
    smtp_host: str | None = Field(default=None, alias="SCRAPABLE_SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SCRAPABLE_SMTP_PORT")
    smtp_username: str | None = Field(default=None, alias="SCRAPABLE_SMTP_USERNAME")
    smtp_password: SecretStr | None = Field(default=None, alias="SCRAPABLE_SMTP_PASSWORD")
    smtp_from: str = Field(default="Scrapable <scrapable@localhost>", alias="SCRAPABLE_SMTP_FROM")
    smtp_starttls: bool = Field(default=True, alias="SCRAPABLE_SMTP_STARTTLS")

    # Network safety. Only enable private networks for local development and tests.
    allow_private_networks: bool = Field(
        default=False,
        alias="SCRAPABLE_ALLOW_PRIVATE_NETWORKS",
    )

    # Job capacity and abuse protection.
    max_concurrent_jobs: int = Field(default=2, ge=1, le=16, alias="SCRAPABLE_MAX_CONCURRENT_JOBS")
    max_pending_jobs: int = Field(default=20, ge=1, alias="SCRAPABLE_MAX_PENDING_JOBS")
    max_active_jobs_per_client: int = Field(
        default=2,
        ge=1,
        alias="SCRAPABLE_MAX_ACTIVE_JOBS_PER_CLIENT",
    )
    job_rate_limit_per_minute: int = Field(
        default=20,
        ge=1,
        alias="SCRAPABLE_JOB_RATE_LIMIT_PER_MINUTE",
    )
    job_lease_seconds: int = Field(default=120, ge=10, alias="SCRAPABLE_JOB_LEASE_SECONDS")
    job_max_attempts: int = Field(default=3, ge=1, alias="SCRAPABLE_JOB_MAX_ATTEMPTS")
    browser_recycle_after: int = Field(default=200, ge=1, alias="SCRAPABLE_BROWSER_RECYCLE_AFTER")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins_raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
