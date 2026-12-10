"""Business rules and the split between valid invoices and invoices for review (no LLM calls)."""

import copy

import pytest

from extract_invoices import check, save
from transform_load import load_invoices

GOOD = {
    "invoice_number": "202600001", "issue_date": "2026-04-19", "due_date": "2026-05-19",
    "supplier": {"name": "Test s. r. o.", "ico": "590 743 67"},
    "lines": [
        {"description": "Kalibrácia meradiel", "quantity": 9, "unit": "ks", "unit_price": 29.89, "total": 269.01},
        {"description": "Servis CNC stroja", "quantity": 18, "unit": "hod", "unit_price": 61.17, "total": 1101.06},
    ],
    "subtotal": 1370.07, "vat_rate": 23, "vat_amount": 315.12, "total": 1685.19,
}


def changed(**fields) -> dict:
    return copy.deepcopy(GOOD) | fields


def test_valid_invoice_has_no_problems():
    payload, problems = check(GOOD)
    assert problems == []
    assert payload["supplier"]["ico"] == "59074367"      # spaces removed


@pytest.mark.parametrize("fields, expected", [
    ({"subtotal": 1307.07}, "Súčet položiek"),           # swapped digits
    ({"vat_rate": 20}, "sadzba DPH"),
    ({"vat_amount": 300.0}, "DPH nezodpovedá"),
    ({"total": 1700.0}, "celkom k úhrade"),
    ({"due_date": "2026-04-01"}, "Splatnosť"),
    ({"supplier": {"name": "Test", "ico": "123"}}, "IČO"),
    ({"issue_date": "nečitateľné"}, "issue_date"),
])
def test_problem_is_found(fields, expected):
    _, problems = check(changed(**fields))
    assert any(expected in p for p in problems)


def test_wrong_line_total_is_found():
    bad = changed()
    bad["lines"][0]["total"] = 296.01
    assert any("množstvo × cena" in p for p in check(bad)[1])


def test_invoice_with_problem_is_not_loaded(tmp_path):
    for raw, name in [(GOOD, "a.json"), (changed(invoice_number="202600002", total=1700.0), "b.json")]:
        save(*check(raw), name, tmp_path)
    assert (tmp_path / "review" / "b.json").exists()
    _, invoices, lines = load_invoices(tmp_path / "extracted")
    assert list(invoices["invoice_number"]) == ["202600001"]
    assert set(lines["invoice_number"]) == {"202600001"}


def test_repeated_run_moves_the_invoice(tmp_path):
    save(*check(GOOD), "a.json", tmp_path)
    save(*check(changed(total=1700.0)), "a.json", tmp_path)
    assert not (tmp_path / "extracted" / "a.json").exists()
    save(*check(GOOD), "a.json", tmp_path)
    assert not (tmp_path / "review" / "a.json").exists()
