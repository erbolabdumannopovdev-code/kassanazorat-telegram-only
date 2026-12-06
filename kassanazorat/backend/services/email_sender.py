"""EmailSender interface with HTTP API (Resend/Brevo) and Console adapters (No SMTP)."""

import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("kassanazorat.email")
DEV_EMAIL_OUTBOX: List[Dict[str, str]] = []


class EmailSender(ABC):
    @abstractmethod
    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> Dict[str, Any]:
        raise NotImplementedError


class ConsoleEmailSender(EmailSender):
    """Dev-mode adapter: logs verification/reset links without external SMTP."""

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> Dict[str, Any]:
        logger.info("[CONSOLE EMAIL] To=%s | Subject=%s | Body=%s", to_email, subject, text_body)
        DEV_EMAIL_OUTBOX.append({"to": to_email, "subject": subject, "text": text_body})
        if len(DEV_EMAIL_OUTBOX) > 50:
            DEV_EMAIL_OUTBOX.pop(0)
        return {"sent": True, "provider": "console"}


class HttpApiEmailSender(EmailSender):
    """HTTP API adapter supporting Resend and Brevo without SMTP."""

    def __init__(self, provider: str, api_key: str, from_email: str):
        self.provider = provider.lower()
        self.api_key = api_key
        self.from_email = from_email

    def send(self, to_email: str, subject: str, html_body: str, text_body: str) -> Dict[str, Any]:
        if self.provider == "resend":
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"from": self.from_email, "to": [to_email], "subject": subject, "html": html_body, "text": text_body},
                timeout=8.0,
            )
            return {"sent": resp.status_code in (200, 201), "provider": "resend", "status_code": resp.status_code}

        if self.provider == "brevo":
            resp = httpx.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "sender": {"email": self.from_email, "name": "KassaNazorat"},
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "htmlContent": html_body,
                    "textContent": text_body,
                },
                timeout=8.0,
            )
            return {"sent": resp.status_code in (200, 201, 202), "provider": "brevo", "status_code": resp.status_code}

        raise ValueError(f"Qo'llab-quvvatlanmaydigan EMAIL_PROVIDER: {self.provider}")


def get_email_sender() -> Optional[EmailSender]:
    provider = os.environ.get("EMAIL_PROVIDER", "console").lower()
    api_key = os.environ.get("EMAIL_API_KEY", "").strip()
    from_email = os.environ.get("EMAIL_FROM", "noreply@kassanazorat.uz")
    app_env = os.environ.get("APP_ENV", "development").lower()

    if api_key and provider in ("resend", "brevo"):
        return HttpApiEmailSender(provider, api_key, from_email)
    if app_env == "production":
        # Kalit yo'q bo'lsa production'da email o'chiq (Telegram birlamchi kanal bo'ladi)
        return None
    return ConsoleEmailSender()
