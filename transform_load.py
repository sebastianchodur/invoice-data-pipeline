"""
Cleaning and joining the data in pandas, then loading it into PostgreSQL.

Inputs:
  output/extracted/*.json   valid invoices extracted by the LLM (purchases);
                            invoices in output/review/ are not loaded
  data/sales_orders.csv     sales orders (messy export)

Output: tables suppliers, invoices, invoice_lines, sales_orders and the
dashboard views from sql/views.sql. Prints a cleaning report and two checks.

Run:  uv run transform_load.py
"""

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

# Kategórie nákupu podľa kľúčových slov v názve položky (obohatenie dát)
CATEGORY_RULES = {
    "Materiál": ["tyč", "plech", "rúra"],
    "Spojovací materiál": ["skrutka", "matica", "podložka"],
    "Maziva a chémia": ["olej", "tuk", "odmasťovač"],
    "Náradie": ["vrták", "kotúč", "pás"],
    "Obaly a logistika": ["krabica", "fólia", "preprava"],
    "Služby": ["servis", "kalibrácia"],
}


def categorize(description: str) -> str:
    text = description.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(k in text for k in keywords):
            return category
    return "Ostatné"


# ---------- NÁKUP: faktúry z JSON ----------
def load_invoices(folder="output/extracted"):
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(folder).glob("*.json"))]

    suppliers = pd.DataFrame([r["supplier"] for r in records])
    suppliers["name"] = suppliers["name"].str.strip()
    suppliers = suppliers.drop_duplicates(subset="ico")

    invoices = pd.DataFrame([{
        "invoice_number": r["invoice_number"],
        "supplier_ico": r["supplier"]["ico"],
        "issue_date": r["issue_date"],
        "due_date": r["due_date"],
        "subtotal": r["subtotal"],
        "vat_amount": r["vat_amount"],
        "total": r["total"],
        "currency": r.get("currency", "EUR"),
        "source_file": r.get("source_file"),
    } for r in records])
    invoices["issue_date"] = pd.to_datetime(invoices["issue_date"]).dt.date
    invoices["due_date"] = pd.to_datetime(invoices["due_date"]).dt.date
    invoices = invoices.drop_duplicates(subset="invoice_number")

    lines = pd.DataFrame([
        {"invoice_number": r["invoice_number"], "line_no": n, **line}
        for r in records for n, line in enumerate(r["lines"], 1)
    ])
    lines["description"] = lines["description"].str.strip()
    lines["category"] = lines["description"].apply(categorize)

    return suppliers, invoices, lines


# ---------- PREDAJ: objednávky z CSV ----------
def parse_date(value: str):
    value = str(value).replace(" ", "")
    fmt = "%Y-%m-%d" if "-" in value else "%d.%m.%Y"
    return pd.to_datetime(value, format=fmt, errors="coerce")


def load_orders(path="data/sales_orders.csv"):
    df = pd.read_csv(path, sep=";", dtype=str)
    report = {"riadkov na vstupe": len(df)}

    before = len(df)
    df = df.drop_duplicates()
    report["odstránené duplicity"] = before - len(df)

    # medzery a veľké/malé písmená v menách zákazníkov
    df["customer"] = df["customer"].str.strip()
    fixed_case = df["customer"].str.isupper().sum()
    df["customer"] = df["customer"].where(~df["customer"].str.isupper(), df["customer"].str.title())
    df["customer"] = df["customer"].str.replace(" S. R. O.", " s. r. o.", regex=False)
    report["opravené mená zákazníkov"] = int(fixed_case)

    # čísla s desatinnou čiarkou -> bodka
    report["opravené čísla s čiarkou"] = int(df["unit_price"].str.contains(",").sum())
    df["unit_price"] = df["unit_price"].str.replace(",", ".").astype(float)

    # tri rôzne formáty dátumu -> jeden
    df["order_date"] = df["order_date"].apply(parse_date).dt.date

    # chýbajúca krajina -> doplníme "Neuvedené", chýbajúce množstvo -> riadok vyradíme
    report["doplnená chýbajúca krajina"] = int(df["country"].isna().sum())
    df["country"] = df["country"].fillna("Neuvedené")
    report["vyradené (chýba množstvo)"] = int(df["quantity"].isna().sum())
    df = df.dropna(subset=["quantity", "order_date"])
    df["quantity"] = df["quantity"].astype(int)

    df["revenue"] = (df["quantity"] * df["unit_price"]).round(2)
    report["riadkov po vyčistení"] = len(df)
    return df, report


def main():
    url = (
        f"postgresql+psycopg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
        f"@{os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}/{os.getenv('POSTGRES_DB')}"
    )
    engine = create_engine(url)

    suppliers, invoices, lines = load_invoices()
    orders, report = load_orders()

    print("=== Čistenie objednávok ===")
    for k, v in report.items():
        print(f"  {k}: {v}")

    with engine.begin() as conn:
        conn.exec_driver_sql(Path("sql/schema.sql").read_text(encoding="utf-8"))
        suppliers.to_sql("suppliers", conn, if_exists="append", index=False)
        invoices.to_sql("invoices", conn, if_exists="append", index=False)
        lines.to_sql("invoice_lines", conn, if_exists="append", index=False)
        orders.to_sql("sales_orders", conn, if_exists="append", index=False)
        conn.exec_driver_sql(Path("sql/views.sql").read_text(encoding="utf-8"))

    print("\n=== Nahraté do Postgres ===")
    print(f"  suppliers: {len(suppliers)} | invoices: {len(invoices)} | invoice_lines: {len(lines)} | sales_orders: {len(orders)}")

    print("\n=== Kontrola: rebríček dodávateľov ===")
    print(pd.read_sql("SELECT * FROM v_supplier_ranking ORDER BY rank", engine).to_string(index=False))
    print("\n=== Kontrola: mesačná marža ===")
    print(pd.read_sql("SELECT * FROM v_monthly_margin ORDER BY month", engine).to_string(index=False))


if __name__ == "__main__":
    main()
