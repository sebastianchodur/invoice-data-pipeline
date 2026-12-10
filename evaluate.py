"""
Extraction accuracy.

Compares the LLM output (output/extracted/ and output/review/) with the correct values
(data/ground_truth.json) field by field and checks every line item total.

Run:  uv run evaluate.py
"""

import json
from pathlib import Path

FIELDS = [
    "invoice_number", "issue_date", "due_date",
    "supplier.name", "supplier.ico", "supplier.iban",
    "subtotal", "vat_amount", "total",
]


def get(d: dict, path: str):
    for key in path.split("."):
        d = (d or {}).get(key)
    return d


def same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 0.01
    return str(a).replace(" ", "").lower() == str(b).replace(" ", "").lower()


def main():
    truth = {t["file"]: t for t in json.loads(Path("data/ground_truth.json").read_text(encoding="utf-8"))}
    # invoices sent to review count too, otherwise the mistakes would disappear from the score
    files = sorted([*Path("output/extracted").glob("*.json"), *Path("output/review").glob("*.json")])

    correct = total = 0
    lines_ok = 0
    per_field = {f: 0 for f in FIELDS}
    mistakes = []

    for f in files:
        pred = json.loads(f.read_text(encoding="utf-8"))
        gt = truth[pred["source_file"]]
        for field in FIELDS:
            total += 1
            if same(get(pred, field), get(gt, field)):
                correct += 1
                per_field[field] += 1
            else:
                mistakes.append(f"{pred['source_file']} | {field}: LLM={get(pred, field)!r}, správne={get(gt, field)!r}")
        pred_lines = pred.get("lines") or []
        if len(pred_lines) == len(gt["lines"]) and all(
            same(p.get("total"), g["total"]) for p, g in zip(pred_lines, gt["lines"])
        ):
            lines_ok += 1

    n = max(len(files), 1)
    print(f"Vyhodnotených faktúr: {len(files)}")
    print(f"Presnosť polí: {correct}/{total} = {100 * correct / max(total, 1):.1f} %")
    print(f"Faktúry so všetkými položkami správne: {lines_ok}/{len(files)} = {100 * lines_ok / n:.1f} %\n")
    for field, ok in per_field.items():
        print(f"  {field:<16} {100 * ok / n:5.1f} %")
    if mistakes:
        print("\nChyby:")
        for m in mistakes:
            print("  ", m)


if __name__ == "__main__":
    main()
