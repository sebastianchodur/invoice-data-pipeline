# Invoice Data Pipeline

Extracting structured data from PDF invoices with an LLM (Claude) and measuring the accuracy against known correct values.

The project works with 40 synthetic Slovak invoices from 8 fictional suppliers in two different layouts. For every invoice there is a ground truth record (supplier, dates, line items, VAT, totals), so the extraction accuracy is measured exactly instead of estimated.

## Results

Run on 40 invoices with Claude Haiku 5.5:

| Metric | Value |
|---|---|
| Field accuracy (9 fields per invoice) | 360 / 360 (100 %) |
| Invoices with all line items correct | 40 / 40 |
| Invoices sent to human review | 0 |
| Total time | 90 s (2.2 s per invoice) |
| Tokens | 76,609 input, 21,561 output |
| API cost at list prices | about 0.02 USD |

Layout B puts the buyer before the supplier and the totals above the line items, so in the extracted PDF text labels and values come out of order. The model assigned them correctly on all 18 invoices with that layout.

## How it works

```
PDF -> text (pymupdf) -> Claude returns JSON -> validation -> output/extracted/
                                                     |
                                                     +-> problems -> output/review.json
```

- `schema.py` defines the invoice as a Pydantic model. The JSON schema the LLM fills in is generated from this model, so field types and formats are defined in one place.
- Business rules check that every invoice adds up: quantity times unit price equals the line total, line totals add up to the tax base, VAT is 23 % of the base, base plus VAT equals the total, and the due date is not before the issue date.
- Anything that fails validation is saved to `output/review.json` for a person to check instead of being passed on.
- `evaluate.py` compares the output with the ground truth field by field.

## Stack

- Python 3.13, [uv](https://docs.astral.sh/uv/) for dependencies
- Anthropic API (Claude Haiku 5.5), structured output through tool use
- Pydantic for the data model and validation, pymupdf for PDF text
- PostgreSQL 17 with pgvector in Docker
- Faker and fpdf2 for the synthetic invoices

## Project structure

```
generate_invoices.py   synthetic PDF invoices + ground_truth.json
schema.py              invoice model and business rules
extract_invoices.py    PDF -> LLM -> validated JSON
evaluate.py            accuracy against ground truth
learning/              API experiments that preceded the pipeline
scripts/test_setup.py  checks the API key and the database connection
docker-compose.yml     PostgreSQL + pgvector
```

## Running it

```bash
uv sync
cp .env.example .env          # fill in your Anthropic API key and DB credentials
uv run generate_invoices.py --count 40
uv run extract_invoices.py --limit 3   # quick test
uv run extract_invoices.py
uv run evaluate.py
```

The generated invoices (`data/`) and results (`output/`) are not in the repository. The generator uses a fixed seed, so everyone gets the same 40 invoices.

## Learning experiments

The `learning/` folder contains three small scripts written before the pipeline:

1. `learn_01_llm_basics.py`: a basic API call with a system prompt and effort setting, and token usage. A stricter answer format in the system prompt cut the output from 460 to 159 tokens.
2. `learn_02_structured_output.py`: extracting an invoice into JSON with a fixed schema, plus a check that the line items add up to the tax base.
3. `learn_03_tool_use.py`: an agent loop where the model calls Python functions on its own (VAT check, days until due date, conversion to CZK).
