"""Punto de entrada: python -m etl_tipo_cambio [--dry-run] [--days N] [--csv ruta]."""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import replace
from pathlib import Path

from .config import Settings
from .notify import notify
from .pipeline import run

logger = logging.getLogger("etl_tipo_cambio")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="etl_tipo_cambio",
        description="Descarga el tipo de cambio del BCRP, lo limpia, lo carga y envía un reporte.",
    )
    parser.add_argument(
        "--days", type=int, help="Días hacia atrás a descargar (por defecto DAYS_BACK)"
    )
    parser.add_argument("--dry-run", action="store_true", help="Solo extrae y transforma")
    parser.add_argument("--csv", type=Path, help="Exporta el histórico completo a este CSV")
    parser.add_argument("-v", "--verbose", action="store_true", help="Logs en nivel DEBUG")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    settings = Settings.from_env()
    if args.days:
        settings = replace(settings, days_back=args.days)

    try:
        result = run(settings, dry_run=args.dry_run, csv_path=args.csv)
    except Exception as exc:
        logger.exception("El pipeline falló")
        if not args.dry_run and settings.notify_mode != "never":
            notify(settings, "[ERROR] ETL tipo de cambio", f"El pipeline falló:\n{exc!r}")
        return 1

    logger.info(
        "Listo: %d filas válidas, %d cargadas, notificado por: %s",
        result.filas_descargadas,
        result.filas_cargadas,
        ", ".join(result.canales) or "ninguno",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
