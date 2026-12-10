# Invoice Data Pipeline

Extracting structured data from PDF invoices with an LLM (Claude), measuring the accuracy against known correct values, and loading the result together with sales data into PostgreSQL for reporting.

The project works with 40 synthetic Slovak invoices from 8 fictional suppliers in two different layouts. For every invoice there is a ground truth record (supplier, dates, line items, VAT, totals), so the extraction accuracy is measured exactly instead of estimated.

Live demo: https://invoice-pipeline-dashboard.streamlit.app (free hosting: after a period without visitors the app sleeps, click "Yes, get this app back up!" and wait a moment)

![Dashboard](docs/dashboard.png)

## How it works

```
PDF -> text (pymupdf) -> Claude returns JSON -> validation -> output/extracted/
                                                     |
                                                     +-> problems -> output/review/ + review.json
```

- `schema.py` defines the invoice as a Pydantic model. The JSON schema the LLM fills in is generated from this model, so field types and formats are defined in one place.
- Business rules check that every invoice adds up: quantity times unit price equals the line total, line totals add up to the tax base, VAT is 23 % of the base, base plus VAT equals the total, and the due date is not before the issue date.
- An invoice that fails validation goes to `output/review/`, with the reasons in `output/review.json`, for a person to check. Only `output/extracted/` is loaded into the database.
- `evaluate.py` compares the output with the ground truth field by field.

## Cleaning and loading into PostgreSQL

The invoices show what the company buys. A second source, a CSV export of 258 sales orders, shows what it sells. The export is deliberately messy, and `transform_load.py` cleans it in pandas:

| Problem in the export | Rows | Fix |
|---|---|---|
| Duplicate rows (export run twice) | 8 | removed |
| Customer names in capitals with extra spaces | 12 | trimmed, title case |
| Decimal comma in prices | 105 | converted to numbers |
| Three different date formats | all | parsed to one date type |
| Missing country | 4 | filled with "Neuvedené" (not stated) |
| Missing quantity | 9 | row dropped |

241 clean orders remain. Invoice line items get a purchase category (material, fasteners, tools...) from keywords in their description; all 108 lines were matched.

Everything is loaded into four tables with primary and foreign keys (`sql/schema.sql`). Four views (`sql/views.sql`) feed the dashboard:

- `v_monthly_purchases`: purchases per month (aggregation)
- `v_supplier_ranking`: suppliers ranked by spend with their share of the total (JOIN, `RANK()`, `SUM() OVER ()`)
- `v_category_spend`: spend by category and month (JOIN of line items and invoice headers)
- `v_monthly_margin`: sales minus purchases per month with a running total (CTE, `FULL JOIN`, cumulative window sum)

Monthly margin from the view, January to November 2026: sales 131,626 EUR, purchases 76,005 EUR, cumulative margin 55,620 EUR. The biggest supplier accounts for 36.6 % of spend.

## Dashboard

A Streamlit dashboard on top of the SQL views: sales, purchases and their difference, months with a negative margin, suppliers by spend, spend by category, and how many invoices needed human review. A period slider recalculates the whole page.

The dashboard reads the views directly from PostgreSQL. Without a database it falls back to a CSV snapshot of the same views (`dashboard_data/`), which is what the public demo uses.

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

## Running it

```bash
uv sync
cp .env.example .env          # fill in your Anthropic API key and DB credentials
uv run pytest                 # no API key or database needed
uv run generate_invoices.py --count 40
uv run extract_invoices.py --limit 3   # quick test
uv run extract_invoices.py
uv run evaluate.py
docker compose up -d
uv run generate_orders.py
uv run transform_load.py
uv run export_snapshot.py
uv run streamlit run dashboard.py      # http://localhost:8501
```

The generated data (`data/`) and results (`output/`) are not in the repository. Both generators use a fixed seed, so every run produces the same invoices and orders.

## Project structure

```
generate_invoices.py   synthetic PDF invoices + ground_truth.json
schema.py              invoice model and business rules
extract_invoices.py    PDF -> LLM -> validated JSON
evaluate.py            accuracy against ground truth
generate_orders.py     messy sales orders CSV (second data source)
transform_load.py      pandas cleaning + load into PostgreSQL
sql/schema.sql         tables, keys, indexes
sql/views.sql          reporting views
export_snapshot.py     views -> dashboard_data/*.csv
dashboard.py           Streamlit dashboard
tests/                 16 tests: validation, review split, cleaning
learning/              API experiments that preceded the pipeline
scripts/test_setup.py  checks the API key and the database connection
docker-compose.yml     PostgreSQL + pgvector
```

## Learning experiments

The `learning/` folder contains three small scripts written before the pipeline:

1. `learn_01_llm_basics.py`: a basic API call with a system prompt and effort setting, and token usage. A stricter answer format in the system prompt cut the output from 460 to 159 tokens.
2. `learn_02_structured_output.py`: extracting an invoice into JSON with a fixed schema, plus a check that the line items add up to the tax base.
3. `learn_03_tool_use.py`: an agent loop where the model calls Python functions on its own (VAT check, days until due date, conversion to CZK).

## Stack

Python 3.13, uv, Anthropic API (Claude Haiku 5.5, structured output through tool use), Pydantic, pymupdf, pandas, SQLAlchemy, PostgreSQL 17 in Docker, Streamlit, Plotly, Faker and fpdf2 (synthetic invoices), pytest.

## Related projects

Part of a series of automation projects for a manufacturing company, all with fictional data or test websites:

- [policy-rag-assistant](https://github.com/sebastianchodur/policy-rag-assistant): answers questions about internal policies with citations (RAG)
- [price-monitor-agent](https://github.com/sebastianchodur/price-monitor-agent): a browser agent that checks prices in online shops every day
- [lead-research-agents](https://github.com/sebastianchodur/lead-research-agents): three agents that read company websites and pick suitable customers
- [offer-generator](https://github.com/sebastianchodur/offer-generator): turns a customer's request into a priced offer that a salesperson approves
