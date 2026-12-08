"""
Učenie 2: štruktúrovaný výstup (JSON) pomocou tool use.

Trik: modelu dáme "nástroj" s presnou JSON schémou a prikážeme mu ho použiť
(tool_choice). Model tak nevráti voľný text, ale dáta presne v našej štruktúre.
Presne toto zajtra použijeme na vyťahovanie údajov z PDF faktúr.

Spustenie:  uv run learn_02_structured_output.py
"""

import json
import os
from dotenv import load_dotenv
import anthropic

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()

INVOICE_TEXT = """
FAKTÚRA č. 202600002
Dodávateľ: Kotuličová Trade s. r. o., IČO: 38958289
Dátum vystavenia: 5. 7. 2026   Dátum splatnosti: 19. 7. 2026
Strečová fólia 23 µm      3 kotúč   14,29 €    42,87 €
Kartónová krabica         450 ks     1,04 €   468,00 €
Základ dane: 510,87 €   DPH 23 %: 117,50 €   Celkom k úhrade: 628,37 €
"""

# Schéma = "formulár", ktorý musí model vyplniť
INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "currency": {"type": "string"},
        "invoice_number": {"type": "string"},
        "supplier_name": {"type": "string"},
        "supplier_ico": {"type": "string"},
        "issue_date": {"type": "string", "description": "formát YYYY-MM-DD"},
        "due_date": {"type": "string", "description": "formát YYYY-MM-DD"},
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "quantity": {"type": "number"},
                    "unit": {"type": "string"},
                    "unit_price": {"type": "number"},
                    "total": {"type": "number"},
                },
                "required": ["description", "quantity", "unit", "unit_price", "total"],
            },
        },
        "subtotal": {"type": "number"},
        "vat_amount": {"type": "number"},
        "total": {"type": "number"},
    },
    "required": ["invoice_number", "supplier_name", "issue_date", "lines", "total"],
}

response = client.messages.create(
    model=MODEL,
    max_tokens=2000,
    output_config={"effort": "low"},  # temperature už API neprijíma
    tools=[{
        "name": "save_invoice",
        "description": "Uloží údaje vytiahnuté z faktúry. Čísla vracaj ako čísla (1 370,07 € -> 1370.07).",
        "input_schema": INVOICE_SCHEMA,
    }],
    tool_choice={"type": "tool", "name": "save_invoice"},  # model MUSÍ použiť tento nástroj
    messages=[{"role": "user", "content": f"Vytiahni údaje z tejto faktúry:\n{INVOICE_TEXT}"}],
)

data = next(block.input for block in response.content if block.type == "tool_use")
print(json.dumps(data, ensure_ascii=False, indent=2))

# Kontrola: sedí súčet položiek so základom dane?
lines_sum = round(sum(l["total"] for l in data["lines"]), 2)
print("\nSúčet položiek:", lines_sum, "| Základ dane:", data.get("subtotal"),
      "| OK" if lines_sum == data.get("subtotal") else "| NESEDÍ")

# ÚLOHA: pridaj do schémy pole "currency" a spusti znova.
