# Invoice Data Pipeline

Extracting structured data from PDF invoices with an LLM (Claude) and measuring the accuracy against known correct values.

The project works with 40 synthetic Slovak invoices from 8 fictional suppliers in two different layouts. For every invoice there is a ground truth record (supplier, dates, line items, VAT, totals), so the extraction accuracy can be measured exactly instead of estimated.

Work in progress. Extraction from the PDFs and the accuracy measurement are the next step.

## Stack

- Python 3.13, [uv](https://docs.astral.sh/uv/) for dependencies
- Anthropic API (Claude Haiku 5.5), structured output through tool use
- PostgreSQL 17 with pgvector in Docker
- Faker and fpdf2 for the synthetic invoices

## Project structure

```
generate_invoices.py   synthetic PDF invoices + ground_truth.json
src/                   pipeline code
learning/              API experiments that preceded the pipeline
scripts/test_setup.py  checks the API key and the database connection
docker-compose.yml     PostgreSQL + pgvector
```

## Running it

```bash
uv sync
cp .env.example .env          # fill in your Anthropic API key and DB credentials
docker compose up -d
uv run scripts/test_setup.py
uv run generate_invoices.py --count 40
```

The generated invoices go to `data/`, which is not in the repository. The generator uses a fixed seed, so everyone gets the same 40 invoices.

## Learning experiments

The `learning/` folder contains three small scripts written before the pipeline:

1. `learn_01_llm_basics.py`: a basic API call with a system prompt and effort setting, and token usage. A stricter answer format in the system prompt cut the output from 460 to 159 tokens.
2. `learn_02_structured_output.py`: extracting an invoice into JSON with a fixed schema, plus a check that the line items add up to the tax base.
3. `learn_03_tool_use.py`: an agent loop where the model calls Python functions on its own (VAT check, days until due date, conversion to CZK).
