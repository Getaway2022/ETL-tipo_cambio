"""Envío del reporte por Telegram y/o correo. Los canales sin configurar se omiten."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

import requests

from .config import Settings

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
TELEGRAM_MAX_CHARS = 4096


def send_telegram(
    token: str,
    chat_id: str,
    text: str,
    *,
    session: requests.Session | None = None,
    timeout: float = 15,
) -> None:
    http = session or requests.Session()
    response = http.post(
        f"{TELEGRAM_API}/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text[:TELEGRAM_MAX_CHARS]},
        timeout=timeout,
    )
    response.raise_for_status()


def send_email(settings: Settings, subject: str, body: str, smtp_factory=smtplib.SMTP) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.email_from or settings.smtp_user
    msg["To"] = settings.email_to
    msg.set_content(body)

    with smtp_factory(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        smtp.starttls()
        if settings.smtp_user and settings.smtp_password:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


def notify(settings: Settings, subject: str, body: str) -> list[str]:
    """Envía por todos los canales configurados. Un canal caído no bloquea al otro."""
    sent: list[str] = []

    if settings.telegram_enabled:
        try:
            send_telegram(settings.telegram_bot_token, settings.telegram_chat_id, body)
            sent.append("telegram")
        except requests.RequestException as exc:
            # No se registra la URL: contiene el token del bot.
            logger.error("No se pudo enviar a Telegram: %s", type(exc).__name__)

    if settings.email_enabled:
        try:
            send_email(settings, subject, body)
            sent.append("email")
        except (smtplib.SMTPException, OSError) as exc:
            logger.error("No se pudo enviar el correo: %s", exc)

    if not settings.telegram_enabled and not settings.email_enabled:
        logger.info("Sin canales de notificación configurados; se omite el envío")

    return sent
