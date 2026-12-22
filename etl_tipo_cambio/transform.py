"""Transform: limpia y valida los datos crudos del BCRP con pandas."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

# El BCRP usa abreviaturas en español; septiembre aparece como "Set".
MESES = {
    "ene": 1,
    "feb": 2,
    "mar": 3,
    "abr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dic": 12,
}

# Rango de cordura para S/ por US$: descarta valores claramente erróneos.
TC_MIN = 2.0
TC_MAX = 6.0

COLUMNS = ["fecha", "compra", "venta", "spread"]


def parse_bcrp_date(value: str) -> date | None:
    """'01.Dic.26' -> date(2026, 12, 1). Devuelve None si el formato no es válido."""
    try:
        day, month, year = value.strip().split(".")
        year_num = int(year)
        if year_num < 100:
            year_num += 2000
        return date(year_num, MESES[month.lower()], int(day))
    except (AttributeError, ValueError, KeyError):
        return None


def raw_to_dataframe(payload: dict[str, Any]) -> pd.DataFrame:
    """Aplana el JSON del BCRP a un DataFrame sin limpiar (todo como texto)."""
    rows = []
    for period in payload.get("periods", []):
        values = list(period.get("values", []))
        values += [None] * (2 - len(values))
        rows.append({"fecha_raw": period.get("name"), "compra": values[0], "venta": values[1]})
    return pd.DataFrame(rows, columns=["fecha_raw", "compra", "venta"])


def clean(payload: dict[str, Any]) -> pd.DataFrame:
    """Devuelve un DataFrame con columnas fecha, compra, venta, spread listo para cargar."""
    df = raw_to_dataframe(payload)
    total = len(df)
    if df.empty:
        logger.info("No hay periodos para transformar")
        return pd.DataFrame(columns=COLUMNS)

    df["fecha"] = df["fecha_raw"].map(parse_bcrp_date)
    # "n.d." (no disponible) y cualquier texto no numérico pasan a NaN.
    df["compra"] = pd.to_numeric(df["compra"], errors="coerce")
    df["venta"] = pd.to_numeric(df["venta"], errors="coerce")

    df = df.dropna(subset=["fecha", "compra", "venta"])
    df = df[df["compra"].between(TC_MIN, TC_MAX) & df["venta"].between(TC_MIN, TC_MAX)]
    df = df[df["venta"] >= df["compra"]]

    df = df.drop_duplicates(subset="fecha", keep="last").sort_values("fecha")
    df["spread"] = (df["venta"] - df["compra"]).round(4)
    df = df[COLUMNS].reset_index(drop=True)

    descartadas = total - len(df)
    logger.info("Filas válidas: %d de %d (descartadas: %d)", len(df), total, descartadas)
    return df
