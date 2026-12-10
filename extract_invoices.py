"""
LLM extraction of structured data from PDF invoices.

For every invoice:
  1. extracts the text from the PDF (pymupdf)
  2. Claude returns it as JSON through tool use, using a schema generated
     from the Pydantic model in schema.py
  3. Pydantic and business rules validate the result
  4. valid invoices go to output/extracted/, invoices with a problem to
     output/review/ for a human to check (list of reasons: output/review.json).
     Only output/extracted/ is loaded into the database.

Prints processing time and token usage at the end.

Run:
  uv run extract_invoices.py            # all invoices
  uv run extract_invoices.py --limit 3  # first 3 only, for a quick test
"""

import argparse
import json
import os
import time
from pathlib import Path

import anthropic
import pymupdf
from dotenv import load_dotenv
from pydantic import ValidationError

from schema import Invoice, check_business_rules

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")

SYSTEM = (
    "Si systém na spracovanie dodávateľských faktúr. Z textu faktúry vyťahuješ údaje "
    "presne tak, ako sú uvedené. Nič si nevymýšľaj. Čísla vracaj ako čísla "
    "(1 370,07 € -> 1370.07), dátumy vo formáte YYYY-MM-DD, IČO bez medzier. "
    "Pozor: text z PDF môže mať popisy a hodnoty v inom poradí, priraď ich podľa významu."
)

def inline_refs(schema: dict) -> dict:
    """Pydantic dáva vnorené modely do $defs; pre LLM ich vložíme priamo na miesto."""
    defs = schema.pop("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].split("/")[-1]])
            return {k: resolve(v) for k, v in node.items()}
        if isinstance(node, list):
            return [resolve(x) for x in node]
        return node

    return resolve(schema)


# Schému pre LLM vygenerujeme priamo z Pydantic modelu -> jeden zdroj pravdy
TOOL = {
    "name": "save_invoice",
    "description": "Uloží údaje vytiahnuté z jednej faktúry.",
    "input_schema": inline_refs(Invoice.model_json_schema()),
}


def pdf_to_text(path: Path) -> str:
    with pymupdf.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


def extract(text: str, client: anthropic.Anthropic) -> tuple[dict, dict]:
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        output_config={"effort": "low"},  # temperature is no longer accepted by the API
        system=SYSTEM,
        tools=[TOOL],
        tool_choice={"type": "tool", "name": "save_invoice"},
        messages=[{"role": "user", "content": f"Text faktúry:\n\n{text}"}],
    )
    data = next(b.input for b in response.content if b.type == "tool_use")
    usage = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    return data, usage


def check(raw: dict) -> tuple[dict, list[str]]:
    """Validates the model's output. Returns the data to save and a list of problems (empty = valid)."""
    try:
        inv = Invoice.model_validate(raw)
    except ValidationError as e:
        return dict(raw), [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
    return inv.model_dump(mode="json"), check_business_rules(inv)


def save(payload: dict, problems: list[str], name: str, out: Path) -> Path:
    """Valid invoice -> extracted/, invoice with a problem -> review/. Never in both, also after a repeated run."""
    target, other = ("review", "extracted") if problems else ("extracted", "review")
    (out / target).mkdir(parents=True, exist_ok=True)
    (out / other / name).unlink(missing_ok=True)
    path = out / target / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/invoices")
    parser.add_argument("--output", default="output")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    pdfs = sorted(Path(args.input).glob("*.pdf"))[: args.limit]
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic()
    review, tokens_in, tokens_out = [], 0, 0
    started = time.perf_counter()

    for i, pdf in enumerate(pdfs, 1):
        t0 = time.perf_counter()
        raw, usage = extract(pdf_to_text(pdf), client)
        tokens_in += usage["input"]
        tokens_out += usage["output"]

        payload, problems = check(raw)
        payload["source_file"] = pdf.name
        save(payload, problems, f"{pdf.stem}.json", out)

        status = "OK" if not problems else "NA KONTROLU"
        if problems:
            review.append({"file": pdf.name, "problems": problems})
        print(f"[{i}/{len(pdfs)}] {pdf.name}: {status} ({time.perf_counter() - t0:.1f} s)")

    total_s = time.perf_counter() - started
    (out / "review.json").write_text(
        json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n=== Súhrn ===")
    print(f"Faktúr: {len(pdfs)} | bez problémov: {len(pdfs) - len(review)} | na kontrolu: {len(review)}")
    print(f"Čas spolu: {total_s:.0f} s | priemer na faktúru: {total_s / max(len(pdfs), 1):.1f} s")
    print(f"Tokeny: vstup {tokens_in}, výstup {tokens_out}")


if __name__ == "__main__":
    main()
