"""Genera el resumen diario y decide si hay que lanzar una alerta."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True)
class Report:
    fecha: date
    compra: float
    venta: float
    spread: float
    variacion_pct: float | None
    minimo: float
    maximo: float
    dias: int
    umbral_pct: float

    @property
    def alerta(self) -> bool:
        return self.variacion_pct is not None and abs(self.variacion_pct) >= self.umbral_pct


def build_report(history: pd.DataFrame, threshold_pct: float) -> Report | None:
    """Usa el histórico de la BD (no solo lo descargado hoy) para calcular la variación."""
    if history.empty:
        return None

    history = history.sort_values("fecha")
    last = history.iloc[-1]
    variacion = None
    if len(history) >= 2:
        prev_venta = float(history.iloc[-2]["venta"])
        variacion = round((float(last["venta"]) / prev_venta - 1) * 100, 3)

    return Report(
        fecha=last["fecha"],
        compra=float(last["compra"]),
        venta=float(last["venta"]),
        spread=float(last["spread"]),
        variacion_pct=variacion,
        minimo=float(history["venta"].min()),
        maximo=float(history["venta"].max()),
        dias=len(history),
        umbral_pct=threshold_pct,
    )


def format_subject(report: Report) -> str:
    prefix = "ALERTA" if report.alerta else "Reporte"
    return f"[{prefix}] Tipo de cambio {report.fecha:%d/%m/%Y}: S/ {report.venta:.3f}"


def format_message(report: Report) -> str:
    if report.variacion_pct is None:
        variacion = "sin dato previo"
    else:
        flecha = "▲" if report.variacion_pct > 0 else "▼" if report.variacion_pct < 0 else "="
        variacion = f"{flecha} {report.variacion_pct:+.3f}%"

    lines = [
        f"Tipo de cambio SBS - {report.fecha:%d/%m/%Y}",
        "",
        f"Compra:    S/ {report.compra:.3f}",
        f"Venta:     S/ {report.venta:.3f}",
        f"Spread:    S/ {report.spread:.3f}",
        f"Variación: {variacion} vs. día hábil anterior",
        "",
        f"Últimos {report.dias} días hábiles (venta): "
        f"mín S/ {report.minimo:.3f} | máx S/ {report.maximo:.3f}",
    ]
    if report.alerta:
        lines += [
            "",
            f"⚠ La variación superó el umbral de ±{report.umbral_pct}%.",
        ]
    lines += ["", "Fuente: BCRP - series PD04639PD / PD04640PD"]
    return "\n".join(lines)
