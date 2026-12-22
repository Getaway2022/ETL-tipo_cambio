from datetime import date

import pandas as pd
import pytest

from etl_tipo_cambio.report import build_report, format_message, format_subject


def _history(ventas):
    return pd.DataFrame(
        {
            "fecha": [date(2026, 12, d) for d in range(1, len(ventas) + 1)],
            "compra": [v - 0.01 for v in ventas],
            "venta": ventas,
            "spread": [0.01] * len(ventas),
        }
    )


def test_build_report_empty_history():
    assert build_report(_history([]), 0.5) is None


def test_build_report_without_alert():
    report = build_report(_history([3.47, 3.48, 3.481]), threshold_pct=0.5)

    assert report.fecha == date(2026, 12, 3)
    assert report.venta == pytest.approx(3.481)
    assert report.variacion_pct == pytest.approx(0.029, abs=1e-3)
    assert report.minimo == pytest.approx(3.47)
    assert report.maximo == pytest.approx(3.481)
    assert report.dias == 3
    assert not report.alerta


@pytest.mark.parametrize("ventas", [[3.40, 3.45], [3.45, 3.40]])
def test_build_report_alert_on_big_move_both_directions(ventas):
    report = build_report(_history(ventas), threshold_pct=0.5)
    assert report.alerta
    assert "ALERTA" in format_subject(report)
    assert "superó el umbral" in format_message(report)


def test_single_day_has_no_variation():
    report = build_report(_history([3.47]), threshold_pct=0.5)
    assert report.variacion_pct is None
    assert not report.alerta
    assert "sin dato previo" in format_message(report)


def test_format_message_contents():
    report = build_report(_history([3.47, 3.48]), threshold_pct=0.5)
    msg = format_message(report)

    assert "02/12/2026" in msg
    assert "Venta:     S/ 3.480" in msg
    assert "▲" in msg
    assert format_subject(report).startswith("[Reporte]")
