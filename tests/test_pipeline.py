from dataclasses import replace
from datetime import date, timedelta
from unittest.mock import MagicMock

import pandas as pd
import pytest

from etl_tipo_cambio import __main__ as cli
from etl_tipo_cambio.pipeline import run

TODAY = date(2026, 12, 21)


@pytest.fixture
def db_settings(settings, tmp_path):
    return replace(settings, database_url=f"sqlite:///{(tmp_path / 'tc.db').as_posix()}")


def test_run_end_to_end(db_settings, bcrp_payload, tmp_path):
    fetch = MagicMock(return_value=bcrp_payload)
    notifier = MagicMock(return_value=["telegram"])
    csv_path = tmp_path / "out" / "tipo_cambio.csv"

    result = run(db_settings, today=TODAY, fetch=fetch, notifier=notifier, csv_path=csv_path)

    fetch.assert_called_once_with(TODAY - timedelta(days=10), TODAY)
    assert result.filas_descargadas == 5
    assert result.filas_cargadas == 5
    assert result.report.fecha == TODAY
    assert result.canales == ["telegram"]

    subject, body = notifier.call_args.args[1:]
    assert "21/12/2026" in subject
    assert "3.481" in body

    exported = pd.read_csv(csv_path)
    assert len(exported) == 5


def test_run_twice_does_not_duplicate(db_settings, bcrp_payload, tmp_path):
    csv_path = tmp_path / "tc.csv"
    for _ in range(2):
        run(
            db_settings,
            today=TODAY,
            fetch=lambda s, e: bcrp_payload,
            notifier=MagicMock(return_value=[]),
            csv_path=csv_path,
        )
    assert len(pd.read_csv(csv_path)) == 5


def test_dry_run_does_not_touch_db_or_notify(db_settings, bcrp_payload, tmp_path):
    notifier = MagicMock()
    result = run(
        db_settings, today=TODAY, dry_run=True, fetch=lambda s, e: bcrp_payload, notifier=notifier
    )

    assert result.filas_descargadas == 5
    assert result.filas_cargadas == 0
    notifier.assert_not_called()
    assert not (tmp_path / "tc.db").exists()


@pytest.mark.parametrize(("mode", "expected_calls"), [("alert", 0), ("never", 0), ("always", 1)])
def test_notify_mode(db_settings, bcrp_payload, mode, expected_calls):
    notifier = MagicMock(return_value=[])
    run(
        replace(db_settings, notify_mode=mode),
        today=TODAY,
        fetch=lambda s, e: bcrp_payload,
        notifier=notifier,
    )
    # Con estos datos la variación es ~0.09%, menor al umbral de 0.5%.
    assert notifier.call_count == expected_calls


def test_cli_returns_1_and_alerts_on_failure(monkeypatch):
    monkeypatch.setattr(cli, "run", MagicMock(side_effect=RuntimeError("BCRP caído")))
    notify = MagicMock(return_value=[])
    monkeypatch.setattr(cli, "notify", notify)
    monkeypatch.setattr(cli.Settings, "from_env", classmethod(lambda cls: cls()))

    assert cli.main([]) == 1
    subject, body = notify.call_args.args[1:]
    assert "ERROR" in subject
    assert "BCRP caído" in body


def test_cli_success(monkeypatch):
    run_mock = MagicMock()
    run_mock.return_value.canales = []
    run_mock.return_value.filas_descargadas = 3
    run_mock.return_value.filas_cargadas = 3
    monkeypatch.setattr(cli, "run", run_mock)
    monkeypatch.setattr(cli.Settings, "from_env", classmethod(lambda cls: cls()))

    assert cli.main(["--days", "3", "--dry-run"]) == 0
    settings = run_mock.call_args.args[0]
    assert settings.days_back == 3
    assert run_mock.call_args.kwargs["dry_run"] is True
