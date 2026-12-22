from datetime import date

import pytest

from etl_tipo_cambio.transform import COLUMNS, clean, parse_bcrp_date, raw_to_dataframe


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("01.Dic.26", date(2026, 12, 1)),
        ("15.Set.25", date(2025, 9, 15)),
        ("15.Sep.25", date(2025, 9, 15)),
        ("03.ene.24", date(2024, 1, 3)),
        ("29.Feb.24", date(2024, 2, 29)),
    ],
)
def test_parse_bcrp_date_valid(raw, expected):
    assert parse_bcrp_date(raw) == expected


@pytest.mark.parametrize("raw", ["", "2026-12-01", "01.Xyz.26", "31.Feb.26", None])
def test_parse_bcrp_date_invalid_returns_none(raw):
    assert parse_bcrp_date(raw) is None


def test_raw_to_dataframe_shape(bcrp_payload):
    df = raw_to_dataframe(bcrp_payload)
    assert len(df) == 6
    assert list(df.columns) == ["fecha_raw", "compra", "venta"]


def test_clean_drops_nd_and_sorts(bcrp_payload):
    df = clean(bcrp_payload)

    assert list(df.columns) == COLUMNS
    assert len(df) == 5  # se descarta el 08.Dic (n.d.)
    assert df["fecha"].tolist() == sorted(df["fecha"].tolist())
    assert date(2026, 12, 8) not in df["fecha"].tolist()


def test_clean_converts_to_float_and_computes_spread(bcrp_payload):
    df = clean(bcrp_payload)
    last = df.iloc[-1]

    assert last["fecha"] == date(2026, 12, 21)
    assert last["compra"] == pytest.approx(3.47)
    assert last["venta"] == pytest.approx(3.481)
    assert last["spread"] == pytest.approx(0.011)


def test_clean_discards_out_of_range_and_inverted_values():
    payload = {
        "periods": [
            {"name": "01.Dic.26", "values": ["34.70", "34.80"]},  # coma mal puesta
            {"name": "02.Dic.26", "values": ["3.50", "3.40"]},  # venta < compra
            {"name": "03.Dic.26", "values": ["3.47", "3.48"]},
        ]
    }
    df = clean(payload)
    assert df["fecha"].tolist() == [date(2026, 12, 3)]


def test_clean_deduplicates_keeping_last():
    payload = {
        "periods": [
            {"name": "03.Dic.26", "values": ["3.40", "3.41"]},
            {"name": "03.Dic.26", "values": ["3.47", "3.48"]},
        ]
    }
    df = clean(payload)
    assert len(df) == 1
    assert df.iloc[0]["venta"] == pytest.approx(3.48)


def test_clean_handles_missing_values_and_empty_payload():
    assert clean({"periods": []}).empty
    assert clean({}).empty
    assert clean({"periods": [{"name": "03.Dic.26", "values": ["3.47"]}]}).empty
