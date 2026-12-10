"""Cleaning of the sales orders export."""

from datetime import date

import pytest

from transform_load import categorize, load_orders, parse_date

HEADER = "order_id;order_date;customer;country;product;quantity;unit_price\n"


@pytest.mark.parametrize("text", ["2026-03-05", "05.03.2026", "05. 03. 2026"])
def test_three_date_formats(text):
    assert parse_date(text).date() == date(2026, 3, 5)


def test_orders_are_cleaned(tmp_path):
    row = "OBJ-1;05.03.2026;  NOVÁK STAVBY S. R. O. ;Česko;Hriadeľ H-20;2;22,50\n"
    csv = tmp_path / "orders.csv"
    csv.write_text(HEADER + row + row                                             # duplicate
                   + "OBJ-2;2026-03-06;Kováč Technik s. r. o.;;Hriadeľ H-20;1;30.0\n"   # no country
                   + "OBJ-3;2026-03-07;Kováč Technik s. r. o.;Česko;Hriadeľ H-20;;30.0\n",  # no quantity
                   encoding="utf-8")
    df, report = load_orders(csv)
    assert list(df["order_id"]) == ["OBJ-1", "OBJ-2"]
    assert df.iloc[0]["customer"] == "Novák Stavby s. r. o."
    assert df.iloc[0]["revenue"] == 45.0
    assert df.iloc[1]["country"] == "Neuvedené"
    assert report["odstránené duplicity"] == 1 and report["vyradené (chýba množstvo)"] == 1


def test_categories():
    assert categorize("Skrutka M8x30 DIN 933") == "Spojovací materiál"
    assert categorize("Niečo neznáme") == "Ostatné"
