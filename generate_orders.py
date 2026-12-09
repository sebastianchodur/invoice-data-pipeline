"""
Synthetic sales orders, the second data source.

Invoices are purchases (what the company pays suppliers), orders are sales
(what it earns on its products). Together they give a monthly margin.

The CSV is deliberately messy, like a real export: duplicate rows, extra
spaces, names in capitals, decimal commas, three date formats and missing
values. transform_load.py cleans it.

Run:  uv run generate_orders.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

SEED = 7

PRODUCTS = [  # výrobky modelovej firmy: (názov, cena za kus min-max)
    ("Oceľová konzola K-100", 8, 14),
    ("Hriadeľ H-20", 22, 38),
    ("Montážny rám MR-3", 120, 190),
    ("Nerezový držiak ND-5", 15, 26),
    ("Zváraný podstavec ZP-1", 260, 410),
]
COUNTRIES = ["Slovensko", "Česko", "Rakúsko", "Nemecko", "Poľsko"]


def messy_date(d: date) -> str:
    return random.choice([d.isoformat(), d.strftime("%d.%m.%Y"), d.strftime("%d. %m. %Y")])


def main():
    random.seed(SEED)
    fake = Faker("sk_SK")
    Faker.seed(SEED)
    customers = [f"{fake.last_name()} {random.choice(['Stavby', 'Montáže', 'Technik', 'Systems'])} s. r. o."
                 for _ in range(15)]

    rows = []
    for i in range(1, 251):
        d = date(2026, 1, 1) + timedelta(days=random.randint(0, 333))
        name, lo, hi = random.choice(PRODUCTS)
        price = round(random.uniform(lo, hi), 2)
        customer = random.choice(customers)
        row = {
            "order_id": f"OBJ-{i:05d}",
            "order_date": messy_date(d),
            "customer": customer,
            "country": random.choice(COUNTRIES),
            "product": name,
            "quantity": str(random.randint(1, 10)),
            "unit_price": f"{price}".replace(".", ",") if random.random() < 0.4 else f"{price}",
        }
        # vnesieme typické chyby z reálnych exportov
        r = random.random()
        if r < 0.05:
            row["customer"] = f"  {customer.upper()} "      # medzery a veľké písmená
        elif r < 0.08:
            row["country"] = ""                              # chýbajúca krajina
        elif r < 0.10:
            row["quantity"] = ""                             # chýbajúce množstvo
        rows.append(row)

    rows += random.sample(rows, 8)  # duplicitné riadky (export spustený dvakrát)
    random.shuffle(rows)

    out = Path("data/sales_orders.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Hotovo: {len(rows)} riadkov v {out}")


if __name__ == "__main__":
    main()
