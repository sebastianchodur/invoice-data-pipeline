"""
Environment check: one call to the Claude API and one query to PostgreSQL.

Run:  uv run scripts/test_setup.py   (needs `docker compose up -d`)
"""

import os
from dotenv import load_dotenv
import anthropic, psycopg

load_dotenv()

# 1) LLM
client = anthropic.Anthropic()
msg = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=50,
    messages=[{"role": "user", "content": "Povedz ahoj jednou vetou."}],
)
print("LLM:", msg.content[0].text)

# 2) Databáza
with psycopg.connect(
    host="localhost", port=5432,
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
    dbname=os.getenv("POSTGRES_DB"),
) as conn:
    print("DB:", conn.execute("SELECT version();").fetchone()[0][:40])
