"""
Tool use: Claude decides when to call Python functions.

The model gets three tools: VAT check (check_vat), number of days until the
due date (days_until_due) and conversion of the invoice total to CZK at a
given rate (convert_to_czk). An agent loop runs every tool call the model
asks for, sends the result back and repeats until the model answers. For the
sample question the model computed the total (628.37 EUR) on its own and
passed it to convert_to_czk.

Run:  uv run learning/learn_03_tool_use.py
"""

import os
from datetime import date
from dotenv import load_dotenv
import anthropic

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()


# --- functions the model can call ---
def check_vat(subtotal: float, vat_amount: float, rate: float = 23) -> str:
    expected = round(subtotal * rate / 100, 2)
    ok = abs(expected - vat_amount) < 0.02
    return f"Očakávaná DPH {expected} €, na faktúre {vat_amount} € -> {'SEDÍ' if ok else 'NESEDÍ'}"


def days_until_due(issue_date: str, due_date: str) -> str:
    d = (date.fromisoformat(due_date) - date.fromisoformat(issue_date)).days
    return f"Splatnosť je {d} dní."


def convert_to_czk(amount_eur: float, rate: float) -> str:
    czk = round(amount_eur * rate, 2)
    return f"{amount_eur} € pri kurze {rate} CZK/€ = {czk} CZK"


FUNCTIONS = {
    "check_vat": check_vat,
    "days_until_due": days_until_due,
    "convert_to_czk": convert_to_czk,
}

TOOLS = [
    {
        "name": "check_vat",
        "description": "Overí, či DPH na faktúre zodpovedá základu dane a sadzbe.",
        "input_schema": {
            "type": "object",
            "properties": {
                "subtotal": {"type": "number"},
                "vat_amount": {"type": "number"},
                "rate": {"type": "number", "description": "sadzba v %, predvolene 23"},
            },
            "required": ["subtotal", "vat_amount"],
        },
    },
    {
        "name": "days_until_due",
        "description": "Spočíta počet dní medzi vystavením a splatnosťou. Dátumy vo formáte YYYY-MM-DD.",
        "input_schema": {
            "type": "object",
            "properties": {
                "issue_date": {"type": "string"},
                "due_date": {"type": "string"},
            },
            "required": ["issue_date", "due_date"],
        },
    },
    {
        "name": "convert_to_czk",
        "description": "Prepočíta sumu v eurách na české koruny podľa zadaného kurzu.",
        "input_schema": {
            "type": "object",
            "properties": {
                "amount_eur": {"type": "number", "description": "suma v EUR"},
                "rate": {"type": "number", "description": "kurz CZK za 1 EUR"},
            },
            "required": ["amount_eur", "rate"],
        },
    },
]

messages = [{
    "role": "user",
    "content": "Faktúra: vystavená 5. 7. 2026, splatná 19. 7. 2026, základ 510,87 €, DPH 117,50 €. "
               "Sedí DPH, aká je splatnosť a koľko je celková suma v CZK pri kurze 25,2?",
}]

# agent loop: while the model asks for tools, run them and send the results back
while True:
    response = client.messages.create(model=MODEL, max_tokens=800, tools=TOOLS, messages=messages)
    messages.append({"role": "assistant", "content": response.content})

    if response.stop_reason != "tool_use":
        break

    results = []
    for block in response.content:
        if block.type == "tool_use":
            print(f"-> model volá {block.name}({block.input})")
            output = FUNCTIONS[block.name](**block.input)
            print(f"   výsledok: {output}")
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
    messages.append({"role": "user", "content": results})

print("\nOdpoveď modelu:")
print("".join(b.text for b in response.content if b.type == "text"))
