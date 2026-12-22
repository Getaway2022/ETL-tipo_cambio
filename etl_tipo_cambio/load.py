"""Load: guarda los datos en PostgreSQL (o SQLite en desarrollo) con upsert idempotente."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Engine,
    MetaData,
    Numeric,
    String,
    Table,
    create_engine,
    select,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

logger = logging.getLogger(__name__)

metadata = MetaData()

tipo_cambio = Table(
    "tipo_cambio",
    metadata,
    Column("fecha", Date, primary_key=True),
    Column("compra", Numeric(8, 4, asdecimal=False), nullable=False),
    Column("venta", Numeric(8, 4, asdecimal=False), nullable=False),
    Column("spread", Numeric(8, 4, asdecimal=False), nullable=False),
    Column("fuente", String(50), nullable=False),
    Column("actualizado_en", DateTime(timezone=True), nullable=False),
)

UPDATABLE = ("compra", "venta", "spread", "fuente", "actualizado_en")


def normalize_url(url: str) -> str:
    """Usa el driver psycopg 3 para URLs de Postgres (Neon/Supabase dan 'postgres://')."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def get_engine(url: str) -> Engine:
    url = normalize_url(url)
    if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, pool_pre_ping=True)


def create_schema(engine: Engine) -> None:
    metadata.create_all(engine)


INSERTS = {"postgresql": pg_insert, "sqlite": sqlite_insert}


def _insert_for(engine: Engine):
    dialect = engine.dialect.name
    if dialect not in INSERTS:
        raise NotImplementedError(f"Base de datos no soportada: {dialect}")
    return INSERTS[dialect]


def upsert(df: pd.DataFrame, engine: Engine, fuente: str = "BCRP") -> int:
    """Inserta o actualiza por fecha. Ejecutarlo dos veces con los mismos datos no duplica."""
    if df.empty:
        logger.info("Nada que cargar")
        return 0

    now = datetime.now(UTC)
    records = [
        {
            "fecha": row["fecha"],
            "compra": float(row["compra"]),
            "venta": float(row["venta"]),
            "spread": float(row["spread"]),
            "fuente": fuente,
            "actualizado_en": now,
        }
        for row in df.to_dict("records")
    ]

    insert = _insert_for(engine)
    stmt = insert(tipo_cambio).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=["fecha"],
        set_={col: stmt.excluded[col] for col in UPDATABLE},
    )
    with engine.begin() as conn:
        conn.execute(stmt)

    logger.info("Upsert de %d filas en tipo_cambio", len(records))
    return len(records)


def read_history(engine: Engine, limit: int | None = 30) -> pd.DataFrame:
    """Últimos `limit` días guardados, ordenados de más antiguo a más reciente."""
    query = select(
        tipo_cambio.c.fecha, tipo_cambio.c.compra, tipo_cambio.c.venta, tipo_cambio.c.spread
    ).order_by(tipo_cambio.c.fecha.desc())
    if limit is not None:
        query = query.limit(limit)

    with engine.connect() as conn:
        rows = conn.execute(query).mappings().all()

    df = pd.DataFrame(rows, columns=["fecha", "compra", "venta", "spread"])
    return df.sort_values("fecha").reset_index(drop=True)
