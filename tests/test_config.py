import pytest

from etl_tipo_cambio.config import DEFAULT_DATABASE_URL, Settings


def test_defaults_from_empty_env():
    s = Settings.from_env({})
    assert s.database_url == DEFAULT_DATABASE_URL
    assert s.days_back == 10
    assert s.notify_mode == "always"
    assert not s.telegram_enabled
    assert not s.email_enabled


def test_empty_strings_are_treated_as_missing():
    # GitHub Actions pasa "" cuando un secreto no está definido.
    s = Settings.from_env({"DATABASE_URL": "", "TELEGRAM_BOT_TOKEN": " ", "DAYS_BACK": ""})
    assert s.database_url == DEFAULT_DATABASE_URL
    assert s.telegram_bot_token is None
    assert s.days_back == 10


def test_reads_all_values():
    s = Settings.from_env(
        {
            "DATABASE_URL": "postgresql://u:p@h/db",
            "DAYS_BACK": "5",
            "ALERT_THRESHOLD_PCT": "1.2",
            "NOTIFY_MODE": "ALERT",
            "TELEGRAM_BOT_TOKEN": "t",
            "TELEGRAM_CHAT_ID": "c",
            "SMTP_HOST": "smtp.gmail.com",
            "SMTP_PORT": "465",
            "SMTP_USER": "u@gmail.com",
            "EMAIL_TO": "d@gmail.com",
        }
    )
    assert s.days_back == 5
    assert s.alert_threshold_pct == 1.2
    assert s.notify_mode == "alert"
    assert s.smtp_port == 465
    assert s.telegram_enabled
    assert s.email_enabled


@pytest.mark.parametrize("env", [{"NOTIFY_MODE": "a veces"}, {"DAYS_BACK": "0"}])
def test_invalid_values_raise(env):
    with pytest.raises(ValueError):
        Settings.from_env(env)
