from datetime import date

import pandas as pd
import pytest

from etl_tipo_cambio.load import normalize_url, read_history, upsert
from etl_tipo_cambio.transform import clean


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        (
            "postgresql://u:p@host/db?sslmode=require",
            "postgresql+psycopg://u:p@host/db?sslmode=require",
        ),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("sqlite:///data/x.db", "sqlite:///data/x.db"),
    ],
)
def test_normalize_url(url, expected):
    assert normalize_url(url) == expected


def test_upsert_inserts_rows(engine, bcrp_payload):
    df = clean(bcrp_payload)

    assert upsert(df, engine) == 5
    history = read_history(engine)
    assert len(history) == 5
    assert history.iloc[-1]["fecha"] == date(2026, 12, 21)
    assert history.iloc[-1]["venta"] == pytest.approx(3.481)


def test_upsert_is_idempotent_and_updates(engine, bcrp_payload):
    df = clean(bcrp_payload)
    upsert(df, engine)
    upsert(df, engine)
    assert len(read_history(engine)) == 5

    corrected = pd.DataFrame(
        [{"fecha": date(2026, 12, 21), "compra": 3.46, "venta": 3.49, "spread": 0.03}]
    )
    upsert(corrected, engine)

    history = read_history(engine)
    assert len(history) == 5
    assert history.iloc[-1]["venta"] == pytest.approx(3.49)


def test_upsert_empty_dataframe(engine):
    assert upsert(pd.DataFrame(columns=["fecha", "compra", "venta", "spread"]), engine) == 0
    assert read_history(engine).empty


def test_read_history_limit_returns_most_recent(engine, bcrp_payload):
    upsert(clean(bcrp_payload), engine)

    history = read_history(engine, limit=2)
    assert history["fecha"].tolist() == [date(2026, 12, 18), date(2026, 12, 21)]
