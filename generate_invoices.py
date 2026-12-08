"""
Synthetic invoice generator.

Creates Slovak PDF invoices from fictional suppliers to a fictional
manufacturing company, in two different layouts, plus ground_truth.json with
the correct values. The ground truth is used to measure how accurately the
LLM extracts data from the PDFs. A fixed seed makes the dataset reproducible.

All companies and data are fictional.

Run:  uv run generate_invoices.py --count 40
"""

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from fpdf import FPDF

SEED = 42
VAT_RATE = 23  # sadzba DPH na Slovensku od roku 2025 (%)

# Odberateľ = naša modelová výrobná firma (vymyslená)
BUYER = {
    "name": "Modelová výroba s. r. o.",
    "address": "Priemyselná 12, 010 01 Žilina",
    "ico": "99000001",
    "dic": "2099000001",
    "ic_dph": "SK2099000001",
}

# Čo výrobná firma nakupuje: kategória -> [(položka, jednotka, min cena, max cena)]
CATALOG = {
    "Materiál": [
        ("Oceľová tyč S235 Ø20 mm", "m", 4.5, 9.0),
        ("Hliníkový plech 2 mm", "m2", 18.0, 32.0),
        ("Nerezová rúra 40x2 mm", "m", 11.0, 21.0),
    ],
    "Spojovací materiál": [
        ("Skrutka M8x30 DIN 933", "ks", 0.08, 0.25),
        ("Matica M8 DIN 934", "ks", 0.03, 0.10),
        ("Podložka 8,4 DIN 125", "ks", 0.01, 0.05),
    ],
    "Maziva a chémia": [
        ("Priemyselný olej ISO VG 68", "l", 3.5, 7.5),
        ("Mazací tuk lítiový", "kg", 6.0, 14.0),
        ("Odmasťovač priemyselný", "l", 2.5, 6.0),
    ],
    "Náradie": [
        ("Vrták HSS Ø8 mm", "ks", 2.0, 6.0),
        ("Rezný kotúč 125 mm", "ks", 0.9, 2.5),
        ("Brúsny pás 75x2000 mm", "ks", 3.0, 8.0),
    ],
    "Obaly a logistika": [
        ("Kartónová krabica 600x400x400", "ks", 0.9, 2.2),
        ("Strečová fólia 23 µm", "kotúč", 9.0, 16.0),
        ("Preprava – paleta", "ks", 35.0, 90.0),
    ],
    "Služby": [
        ("Servis CNC stroja", "hod", 45.0, 75.0),
        ("Kalibrácia meradiel", "ks", 25.0, 60.0),
    ],
}

# Font s diakritikou: najprv macOS, potom Linux
FONT_CANDIDATES = [
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def find_font():
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists() and Path(bold).exists():
            return regular, bold
    raise FileNotFoundError("Nenašiel som font s diakritikou. Doplň cestu do FONT_CANDIDATES.")


def make_suppliers(fake, n=8):
    suppliers = []
    categories = list(CATALOG)
    for i in range(n):
        ico = f"{random.randint(30000000, 59999999)}"
        dic = f"20{random.randint(10000000, 99999999)}"
        suppliers.append({
            "name": f"{fake.last_name()} {random.choice(['Trade', 'Industry', 'Supply', 'Tech', 'Servis'])} s. r. o.",
            "address": f"{fake.street_address()}, {fake.postcode()} {fake.city()}",
            "ico": ico,
            "dic": dic,
            "ic_dph": f"SK{dic}",
            "iban": f"SK{random.randint(10, 99)} {random.randint(1000, 9999)} "
                    f"{random.randint(1000, 9999)} {random.randint(1000, 9999)} "
                    f"{random.randint(1000, 9999)} {random.randint(1000, 9999)}",
            # každý dodávateľ predáva 1–2 kategórie
            "categories": random.sample(categories, k=random.choice([1, 2])),
        })
    return suppliers


def make_invoice(idx, supplier):
    issue = date(2026, 1, 1) + timedelta(days=random.randint(0, 333))
    due = issue + timedelta(days=random.choice([14, 30]))
    pool = [item for c in supplier["categories"] for item in CATALOG[c]]
    lines = []
    for name, unit, lo, hi in random.sample(pool, k=min(len(pool), random.randint(1, 5))):
        qty = random.randint(1, 20) if unit in ("hod", "kotúč") or hi > 30 else random.randint(10, 500)
        unit_price = round(random.uniform(lo, hi), 2)
        lines.append({
            "description": name,
            "quantity": qty,
            "unit": unit,
            "unit_price": unit_price,
            "total": round(qty * unit_price, 2),
        })
    subtotal = round(sum(l["total"] for l in lines), 2)
    vat = round(subtotal * VAT_RATE / 100, 2)
    number = f"{issue.year}{idx:05d}"
    return {
        "file": f"faktura_{number}.pdf",
        "invoice_number": number,
        "variable_symbol": number,
        "issue_date": issue.isoformat(),
        "due_date": due.isoformat(),
        "supplier": {k: v for k, v in supplier.items() if k != "categories"},
        "buyer": BUYER,
        "currency": "EUR",
        "lines": lines,
        "subtotal": subtotal,
        "vat_rate": VAT_RATE,
        "vat_amount": vat,
        "total": round(subtotal + vat, 2),
        "layout": random.choice(["A", "B"]),
    }


def eur(x):
    return f"{x:,.2f} €".replace(",", " ").replace(".", ",")


def sk_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)}. {int(m)}. {y}"


def render_pdf(inv, path, fonts):
    pdf = FPDF()
    pdf.add_font("F", "", fonts[0])
    pdf.add_font("F", "B", fonts[1])
    pdf.add_page()
    s, b = inv["supplier"], inv["buyer"]

    def party(title, p, x, y):
        pdf.set_xy(x, y)
        pdf.set_font("F", "B", 10)
        pdf.cell(85, 6, title, new_x="LEFT", new_y="NEXT")
        pdf.set_font("F", "", 9)
        for line in (p["name"], p["address"], f"IČO: {p['ico']}", f"DIČ: {p['dic']}", f"IČ DPH: {p['ic_dph']}"):
            pdf.cell(85, 5, line, new_x="LEFT", new_y="NEXT")

    def meta(x, y):
        pdf.set_xy(x, y)
        pdf.set_font("F", "", 9)
        rows = [
            ("Dátum vystavenia:", sk_date(inv["issue_date"])),
            ("Dátum splatnosti:", sk_date(inv["due_date"])),
            ("Variabilný symbol:", inv["variable_symbol"]),
            ("IBAN:", s["iban"]),
        ]
        for k, v in rows:
            pdf.set_x(x)
            pdf.cell(38, 5, k)
            pdf.cell(60, 5, v, new_x="LMARGIN", new_y="NEXT")

    def items(y):
        pdf.set_xy(10, y)
        pdf.set_font("F", "B", 9)
        widths = (80, 20, 15, 35, 40)
        for w, h in zip(widths, ("Položka", "Množstvo", "MJ", "Cena/MJ bez DPH", "Spolu bez DPH")):
            pdf.cell(w, 7, h, border="B")
        pdf.ln()
        pdf.set_font("F", "", 9)
        for l in inv["lines"]:
            vals = (l["description"], str(l["quantity"]), l["unit"], eur(l["unit_price"]), eur(l["total"]))
            for w, v in zip(widths, vals):
                pdf.cell(w, 6, v)
            pdf.ln()

    def totals(x, y):
        pdf.set_xy(x, y)
        rows = [
            ("Základ dane:", eur(inv["subtotal"]), ""),
            (f"DPH {inv['vat_rate']} %:", eur(inv["vat_amount"]), ""),
            ("Celkom k úhrade:", eur(inv["total"]), "B"),
        ]
        for k, v, style in rows:
            pdf.set_x(x)
            pdf.set_font("F", style, 10)
            pdf.cell(45, 6, k)
            pdf.cell(40, 6, v, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("F", "B", 16)
    if inv["layout"] == "A":
        pdf.cell(0, 10, f"FAKTÚRA č. {inv['invoice_number']}", new_x="LMARGIN", new_y="NEXT")
        party("Dodávateľ", s, 10, 25)
        party("Odberateľ", b, 110, 25)
        meta(10, 60)
        items(85)
        totals(110, pdf.get_y() + 8)
    else:  # layout B: iné poradie a súhrn hore
        pdf.cell(0, 10, "Faktúra – daňový doklad", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("F", "", 10)
        pdf.cell(0, 6, f"Číslo: {inv['invoice_number']}", new_x="LMARGIN", new_y="NEXT")
        party("Odberateľ", b, 10, 30)
        party("Dodávateľ", s, 110, 30)
        totals(110, 62)
        meta(10, 62)
        items(90)

    pdf.set_y(-25)
    pdf.set_font("F", "", 7)
    pdf.cell(0, 5, "Modelový doklad vytvorený pre ukážkový projekt. Firmy a údaje sú vymyslené.", align="C")
    pdf.output(str(path))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--out", default="data")
    args = parser.parse_args()

    random.seed(SEED)
    fake = Faker("sk_SK")
    Faker.seed(SEED)
    fonts = find_font()

    out = Path(args.out)
    pdf_dir = out / "invoices"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    suppliers = make_suppliers(fake)
    invoices = []
    for i in range(1, args.count + 1):
        inv = make_invoice(i, random.choice(suppliers))
        render_pdf(inv, pdf_dir / inv["file"], fonts)
        invoices.append(inv)

    (out / "ground_truth.json").write_text(json.dumps(invoices, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Hotovo: {len(invoices)} faktúr v {pdf_dir}/ a ground_truth.json v {out}/")


if __name__ == "__main__":
    main()
