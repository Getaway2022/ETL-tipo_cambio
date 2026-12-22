"""Configuración leída desde variables de entorno (o un archivo .env en local)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv es opcional en producción
    load_dotenv = None

DEFAULT_DATABASE_URL = "sqlite:///data/tipo_cambio.db"
NOTIFY_MODES = ("always", "alert", "never")


def _clean(value: str | None) -> str | None:
    """Convierte cadenas vacías en None (GitHub Actions pasa "" si un secreto no existe)."""
    if value is None:
        return None
    value = value.strip()
    return value or None


@dataclass(frozen=True)
class Settings:
    database_url: str = DEFAULT_DATABASE_URL
    days_back: int = 10
    alert_threshold_pct: float = 0.5
    notify_mode: str = "always"

    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    email_to: str | None = None

    def __post_init__(self) -> None:
        if self.notify_mode not in NOTIFY_MODES:
            raise ValueError(f"NOTIFY_MODE debe ser uno de {NOTIFY_MODES}, no {self.notify_mode!r}")
        if self.days_back < 1:
            raise ValueError("DAYS_BACK debe ser al menos 1")

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host and self.email_to and (self.email_from or self.smtp_user))

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        if env is None:
            if load_dotenv is not None:
                load_dotenv()
            env = os.environ

        def get(name: str) -> str | None:
            return _clean(env.get(name))

        return cls(
            database_url=get("DATABASE_URL") or DEFAULT_DATABASE_URL,
            days_back=int(get("DAYS_BACK") or 10),
            alert_threshold_pct=float(get("ALERT_THRESHOLD_PCT") or 0.5),
            notify_mode=(get("NOTIFY_MODE") or "always").lower(),
            telegram_bot_token=get("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=get("TELEGRAM_CHAT_ID"),
            smtp_host=get("SMTP_HOST"),
            smtp_port=int(get("SMTP_PORT") or 587),
            smtp_user=get("SMTP_USER"),
            smtp_password=get("SMTP_PASSWORD"),
            email_from=get("EMAIL_FROM"),
            email_to=get("EMAIL_TO"),
        )
