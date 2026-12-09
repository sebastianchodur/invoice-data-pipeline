"""
Invoice data model and validation.

Pydantic checks types and formats (dates, 8-digit company ID). The same model
generates the JSON schema the LLM fills in, so the rules live in one place.
check_business_rules() checks that the invoice also adds up: line totals,
tax base, 23 % VAT, grand total and due date.
"""

from datetime import date
from pydantic import BaseModel, Field, field_validator

VAT_RATE = 23


class Supplier(BaseModel):
    name: str
    ico: str = Field(description="IČO, 8 číslic")
    dic: str | None = None
    ic_dph: str | None = None
    iban: str | None = None

    @field_validator("ico")
    @classmethod
    def ico_8_digits(cls, v: str) -> str:
        v = v.replace(" ", "")
        if not (v.isdigit() and len(v) == 8):
            raise ValueError(f"IČO musí mať 8 číslic, prišlo: {v}")
        return v


class Line(BaseModel):
    description: str
    quantity: float
    unit: str
    unit_price: float
    total: float


class Invoice(BaseModel):
    invoice_number: str
    variable_symbol: str | None = None
    issue_date: date
    due_date: date
    supplier: Supplier
    buyer_ico: str | None = None
    currency: str = "EUR"
    lines: list[Line]
    subtotal: float
    vat_rate: float
    vat_amount: float
    total: float


def check_business_rules(inv: Invoice) -> list[str]:
    """Vráti zoznam problémov. Prázdny zoznam = faktúra je v poriadku."""
    problems = []
    tol = 0.02  # tolerancia na zaokrúhľovanie

    for l in inv.lines:
        if abs(l.quantity * l.unit_price - l.total) > tol:
            problems.append(f"Položka '{l.description}': množstvo × cena ≠ spolu")

    lines_sum = round(sum(l.total for l in inv.lines), 2)
    if abs(lines_sum - inv.subtotal) > tol:
        problems.append(f"Súčet položiek {lines_sum} ≠ základ dane {inv.subtotal}")

    if inv.vat_rate != VAT_RATE:
        problems.append(f"Neočakávaná sadzba DPH {inv.vat_rate} %")

    if abs(inv.subtotal * inv.vat_rate / 100 - inv.vat_amount) > tol:
        problems.append("DPH nezodpovedá základu a sadzbe")

    if abs(inv.subtotal + inv.vat_amount - inv.total) > tol:
        problems.append("Základ + DPH ≠ celkom k úhrade")

    if inv.due_date < inv.issue_date:
        problems.append("Splatnosť je skôr ako vystavenie")

    return problems
