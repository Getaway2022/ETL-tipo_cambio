from __future__ import annotations

import os

import pytest

from etl_tipo_cambio.config import Settings
from etl_tipo_cambio.load import create_schema, get_engine, metadata


@pytest.fixture
def bcrp_payload() -> dict:
    """Respuesta real (recortada) de la API del BCRP, incluye días 'n.d.'."""
    return {
        "config": {
            "title": "Tipo de cambio",
            "series": [
                {"name": "TC Sistema bancario SBS (S/ por US$) - Compra", "dec": "3"},
                {"name": "TC Sistema bancario SBS (S/ por US$) - Venta", "dec": "3"},
            ],
        },
        "periods": [
            {"name": "15.Dic.26", "values": ["3.471", "3.478"]},
            {"name": "16.Dic.26", "values": ["3.473", "3.48"]},
            {"name": "17.Dic.26", "values": ["3.468", "3.474"]},
            {"name": "08.Dic.26", "values": ["n.d.", "n.d."]},
            {"name": "18.Dic.26", "values": ["3.47", "3.478"]},
            {"name": "21.Dic.26", "values": ["3.47", "3.481"]},
        ],
    }


@pytest.fixture
def settings() -> Settings:
    return Settings(database_url="sqlite:///:memory:")


def _engines():
    yield pytest.param("sqlite:///:memory:", id="sqlite")
    # En CI se levanta un Postgres real como servicio y se define TEST_DATABASE_URL.
    pg_url = os.environ.get("TEST_DATABASE_URL")
    yield pytest.param(
        pg_url,
        id="postgres",
        marks=pytest.mark.skipif(not pg_url, reason="TEST_DATABASE_URL no definido"),
    )


@pytest.fixture(params=list(_engines()))
def engine(request):
    eng = get_engine(request.param)
    metadata.drop_all(eng)
    create_schema(eng)
    yield eng
    metadata.drop_all(eng)
    eng.dispose()
