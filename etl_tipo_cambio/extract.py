"""Extract: descarga el tipo de cambio desde la API pública de series estadísticas del BCRP.

Documentación de la API: https://estadisticas.bcrp.gob.pe/estadisticas/series/ayuda/api
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date
from typing import Any

import requests

logger = logging.getLogger(__name__)

BCRP_BASE_URL = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"

# Tipo de cambio del sistema bancario SBS (S/ por US$), frecuencia diaria.
SERIES = {
    "compra": "PD04639PD",
    "venta": "PD04640PD",
}

USER_AGENT = "etl-tipo-cambio/1.0 (+https://github.com)"


class ExtractError(RuntimeError):
    """La API no respondió o devolvió algo que no podemos interpretar."""


def build_url(start: date, end: date, series: list[str] | None = None) -> str:
    if start > end:
        raise ValueError(f"start ({start}) no puede ser posterior a end ({end})")
    codes = "-".join(series or SERIES.values())
    return f"{BCRP_BASE_URL}/{codes}/json/{start:%Y-%m-%d}/{end:%Y-%m-%d}"


def fetch_tipo_cambio(
    start: date,
    end: date,
    *,
    session: requests.Session | None = None,
    retries: int = 3,
    backoff_seconds: float = 2.0,
    timeout: float = 30,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Devuelve el JSON crudo del BCRP. Reintenta con backoff exponencial ante fallos."""
    url = build_url(start, end)
    http = session or requests.Session()
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            logger.info("Descargando %s (intento %d/%d)", url, attempt, retries)
            response = http.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or "periods" not in payload:
                raise ExtractError("La respuesta del BCRP no contiene 'periods'")
            logger.info("Recibidos %d periodos", len(payload["periods"]))
            return payload
        except (requests.RequestException, ValueError, ExtractError) as exc:
            last_error = exc
            logger.warning("Fallo al descargar datos: %s", exc)
            if attempt < retries:
                sleep(backoff_seconds * 2 ** (attempt - 1))

    raise ExtractError(f"No se pudo descargar {url} tras {retries} intentos") from last_error
