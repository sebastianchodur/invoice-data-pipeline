"""
Saves the dashboard views from PostgreSQL to dashboard_data/*.csv,
so the dashboard can run without a database (public demo).

Run:  uv run export_snapshot.py
"""

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
VIEWS = ["v_monthly_margin", "v_supplier_ranking", "v_category_spend"]

url = (
    f"postgresql+psycopg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
    f"@{os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}/{os.getenv('POSTGRES_DB')}"
)
engine = create_engine(url)
out = Path("dashboard_data")
out.mkdir(exist_ok=True)
for v in VIEWS:
    df = pd.read_sql(f"SELECT * FROM {v}", engine)
    df.to_csv(out / f"{v}.csv", index=False)
    print(f"{v}: {len(df)} riadkov")
