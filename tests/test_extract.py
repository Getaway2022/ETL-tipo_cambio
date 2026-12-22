from datetime import date
from unittest.mock import MagicMock

import pytest
import requests

from etl_tipo_cambio.extract import BCRP_BASE_URL, ExtractError, build_url, fetch_tipo_cambio


def _response(json_data=None, status=200, json_error=None):
    resp = MagicMock()
    resp.status_code = status
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"{status}")
    if json_error:
        resp.json.side_effect = json_error
    else:
        resp.json.return_value = json_data
    return resp


def test_build_url():
    url = build_url(date(2026, 12, 1), date(2026, 12, 21))
    assert url == f"{BCRP_BASE_URL}/PD04639PD-PD04640PD/json/2026-12-01/2026-12-21"


def test_build_url_rejects_inverted_range():
    with pytest.raises(ValueError):
        build_url(date(2026, 12, 21), date(2026, 12, 1))


def test_fetch_returns_payload(bcrp_payload):
    session = MagicMock()
    session.get.return_value = _response(bcrp_payload)

    result = fetch_tipo_cambio(date(2026, 12, 1), date(2026, 12, 21), session=session)

    assert result == bcrp_payload
    assert session.get.call_count == 1
    assert "User-Agent" in session.get.call_args.kwargs["headers"]


def test_fetch_retries_then_succeeds(bcrp_payload):
    session = MagicMock()
    session.get.side_effect = [
        requests.ConnectionError("caído"),
        _response(status=503),
        _response(bcrp_payload),
    ]
    sleeps = []

    result = fetch_tipo_cambio(
        date(2026, 12, 1), date(2026, 12, 21), session=session, sleep=sleeps.append
    )

    assert result == bcrp_payload
    assert session.get.call_count == 3
    assert sleeps == [2.0, 4.0]  # backoff exponencial


def test_fetch_raises_after_exhausting_retries():
    session = MagicMock()
    session.get.return_value = _response(json_error=ValueError("no es JSON"))

    with pytest.raises(ExtractError):
        fetch_tipo_cambio(
            date(2026, 12, 1), date(2026, 12, 21), session=session, retries=2, sleep=lambda s: None
        )
    assert session.get.call_count == 2


def test_fetch_rejects_payload_without_periods():
    session = MagicMock()
    session.get.return_value = _response({"error": "sin datos"})

    with pytest.raises(ExtractError):
        fetch_tipo_cambio(
            date(2026, 12, 1), date(2026, 12, 21), session=session, retries=1, sleep=lambda s: None
        )
