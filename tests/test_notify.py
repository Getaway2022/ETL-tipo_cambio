import smtplib
from unittest.mock import MagicMock, patch

import requests

from etl_tipo_cambio.config import Settings
from etl_tipo_cambio.notify import notify, send_email, send_telegram


def test_send_telegram_posts_message():
    session = MagicMock()
    send_telegram("TOKEN", "123", "hola", session=session)

    url = session.post.call_args.args[0]
    assert url == "https://api.telegram.org/botTOKEN/sendMessage"
    assert session.post.call_args.kwargs["json"] == {"chat_id": "123", "text": "hola"}
    session.post.return_value.raise_for_status.assert_called_once()


def test_send_email_uses_starttls_and_login():
    settings = Settings(
        smtp_host="smtp.example.com",
        smtp_user="bot@example.com",
        smtp_password="secret",
        email_to="yo@example.com",
    )
    smtp = MagicMock()
    factory = MagicMock(return_value=smtp)
    smtp.__enter__.return_value = smtp

    send_email(settings, "Asunto", "Cuerpo", smtp_factory=factory)

    factory.assert_called_once_with("smtp.example.com", 587, timeout=30)
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("bot@example.com", "secret")
    msg = smtp.send_message.call_args.args[0]
    assert msg["Subject"] == "Asunto"
    assert msg["From"] == "bot@example.com"
    assert msg["To"] == "yo@example.com"


def test_notify_skips_unconfigured_channels():
    assert notify(Settings(), "s", "b") == []


def test_notify_continues_when_one_channel_fails():
    settings = Settings(
        telegram_bot_token="T",
        telegram_chat_id="1",
        smtp_host="smtp.example.com",
        email_from="bot@example.com",
        email_to="yo@example.com",
    )
    with (
        patch("etl_tipo_cambio.notify.send_telegram", side_effect=requests.ConnectionError()),
        patch("etl_tipo_cambio.notify.send_email") as email,
    ):
        assert notify(settings, "s", "b") == ["email"]
        email.assert_called_once()

    with (
        patch("etl_tipo_cambio.notify.send_telegram"),
        patch("etl_tipo_cambio.notify.send_email", side_effect=smtplib.SMTPException()),
    ):
        assert notify(settings, "s", "b") == ["telegram"]
