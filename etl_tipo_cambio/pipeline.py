"""Orquesta Extract -> Transform -> Load -> Report/Notify."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Settings
from .extract import fetch_tipo_cambio
from .load import create_schema, get_engine, read_history, upsert
from .notify import notify
from .report import Report, build_report, format_message, format_subject
from .transform import clean

logger = logging.getLogger(__name__)

LIMA = ZoneInfo("America/Lima")


@dataclass
class RunResult:
    filas_descargadas: int = 0
    filas_cargadas: int = 0
    report: Report | None = None
    canales: list[str] = field(default_factory=list)


def today_lima() -> date:
    return datetime.now(LIMA).date()


def run(
    settings: Settings,
    *,
    today: date | None = None,
    dry_run: bool = False,
    csv_path: Path | None = None,
    fetch: Callable[..., dict] = fetch_tipo_cambio,
    notifier: Callable[[Settings, str, str], list[str]] = notify,
) -> RunResult:
    end = today or today_lima()
    start = end - timedelta(days=settings.days_back)
    result = RunResult()

    payload = fetch(start, end)
    df = clean(payload)
    result.filas_descargadas = len(df)

    if dry_run:
        logger.info("Modo dry-run: no se escribe en la BD ni se notifica\n%s", df.to_string())
        return result

    engine = get_engine(settings.database_url)
    try:
        create_schema(engine)
        result.filas_cargadas = upsert(df, engine)

        history = read_history(engine, limit=30)
        result.report = build_report(history, settings.alert_threshold_pct)

        if csv_path is not None:
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            read_history(engine, limit=None).to_csv(csv_path, index=False)
            logger.info("Histórico exportado a %s", csv_path)
    finally:
        engine.dispose()

    report = result.report
    if report is None:
        logger.warning("La tabla está vacía; no hay reporte que enviar")
        return result

    logger.info("\n%s", format_message(report))
    should_notify = settings.notify_mode == "always" or (
        settings.notify_mode == "alert" and report.alerta
    )
    if should_notify:
        result.canales = notifier(settings, format_subject(report), format_message(report))

    return result
