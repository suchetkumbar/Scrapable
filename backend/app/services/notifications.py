"""Monitor alerts: webhooks (with Slack and Discord formatting) and optional email."""

from __future__ import annotations

import asyncio
import logging
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlsplit

import httpx

from backend.app.core.config import Settings
from backend.app.services.url_safety import UnsafeUrlError, UrlGuard

logger = logging.getLogger(__name__)

WEBHOOK_TIMEOUT_SECONDS = 10.0
PREVIEW_ITEMS = 5


@dataclass
class Alert:
    """Everything a channel needs to describe one monitor check."""

    event: (
        str  # "monitor.changed" | "monitor.checked" | "monitor.failing" | "monitor.paused" | "monitor.test"
    )
    monitor_id: str
    monitor_name: str
    page_url: str
    monitor_link: str
    headline: str
    summary: dict[str, Any] = field(default_factory=dict)
    result_link: str | None = None
    preview: list[str] = field(default_factory=list)
    error: str | None = None

    def text(self) -> str:
        lines = [f"{self.headline}", self.page_url]
        lines.extend(f"- {item}" for item in self.preview)
        if self.error:
            lines.append(f"Error: {self.error}")
        lines.append(f"Details: {self.result_link or self.monitor_link}")
        return "\n".join(lines)

    def payload(self) -> dict[str, Any]:
        return {
            "event": self.event,
            "monitor": {
                "id": self.monitor_id,
                "name": self.monitor_name,
                "url": self.page_url,
                "link": self.monitor_link,
            },
            "headline": self.headline,
            "summary": self.summary,
            "preview": self.preview,
            "resultLink": self.result_link,
            "error": self.error,
        }


class Notifier:
    def __init__(
        self,
        settings: Settings,
        guard: UrlGuard,
        client: httpx.AsyncClient | None = None,
        proxy_url: str | None = None,
    ) -> None:
        self.settings = settings
        self.proxy_url = proxy_url
        self._guard = guard
        self._client = client

    @property
    def email_enabled(self) -> bool:
        return bool(self.settings.smtp_host)

    async def send(self, alert: Alert, *, webhook_url: str | None, email: str | None) -> dict[str, str]:
        """Deliver to every configured channel. Returns 'sent' or an error message per channel."""
        outcomes: dict[str, str] = {}
        if webhook_url:
            outcomes["webhook"] = await self._send_webhook(alert, webhook_url)
        if email:
            outcomes["email"] = await self._send_email(alert, email)
        return outcomes

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _send_webhook(self, alert: Alert, url: str) -> str:
        try:
            await self._guard.validate_async(url)
        except UnsafeUrlError as exc:
            return f"Webhook address refused: {exc}"

        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=WEBHOOK_TIMEOUT_SECONDS, follow_redirects=False, proxy=self.proxy_url
            )
        try:
            response = await self._client.post(
                url,
                json=webhook_body(alert, url),
                headers={"User-Agent": "ScrapableBot/notifications"},
            )
        except httpx.HTTPError as exc:
            return f"Webhook request failed: {exc.__class__.__name__}"
        if response.headers.get("x-scrapable-egress") == "blocked":
            return "Webhook address refused: it resolves to a private or internal address"
        if not response.is_success:
            return f"Webhook responded with HTTP {response.status_code}"
        return "sent"

    async def _send_email(self, alert: Alert, address: str) -> str:
        if not self.email_enabled:
            return "Email isn't configured on this server"
        message = EmailMessage()
        message["Subject"] = alert.headline
        message["From"] = self.settings.smtp_from
        message["To"] = address
        message.set_content(alert.text())
        try:
            await asyncio.to_thread(self._deliver_email, message)
        except (OSError, smtplib.SMTPException) as exc:
            logger.warning("Email delivery failed for monitor %s", alert.monitor_id, exc_info=True)
            return f"Email delivery failed: {exc.__class__.__name__}"
        return "sent"

    def _deliver_email(self, message: EmailMessage) -> None:
        settings = self.settings
        assert settings.smtp_host is not None
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_username and settings.smtp_password:
                smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            smtp.send_message(message)


def webhook_body(alert: Alert, url: str) -> dict[str, Any]:
    """Slack and Discord incoming webhooks expect their own shapes; everything else gets JSON."""
    host = (urlsplit(url).hostname or "").lower()
    if host == "hooks.slack.com":
        return {"text": alert.text()}
    if host in {"discord.com", "discordapp.com"} and "/api/webhooks/" in url:
        return {"content": alert.text()[:1900]}
    return alert.payload()
