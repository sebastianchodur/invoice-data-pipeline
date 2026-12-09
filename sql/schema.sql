-- Database schema: suppliers, invoices, invoice lines and sales orders.
-- transform_load.py runs it before every load, so each run starts clean.

DROP TABLE IF EXISTS invoice_lines, invoices, suppliers, sales_orders CASCADE;

CREATE TABLE suppliers (
    ico         CHAR(8) PRIMARY KEY,
    name        TEXT NOT NULL,
    dic         TEXT,
    ic_dph      TEXT,
    iban        TEXT
);

CREATE TABLE invoices (
    invoice_number  TEXT PRIMARY KEY,
    supplier_ico    CHAR(8) NOT NULL REFERENCES suppliers(ico),
    issue_date      DATE NOT NULL,
    due_date        DATE NOT NULL,
    subtotal        NUMERIC(12,2) NOT NULL,
    vat_amount      NUMERIC(12,2) NOT NULL,
    total           NUMERIC(12,2) NOT NULL,
    currency        CHAR(3) NOT NULL DEFAULT 'EUR',
    source_file     TEXT
);

CREATE TABLE invoice_lines (
    id              SERIAL PRIMARY KEY,
    invoice_number  TEXT NOT NULL REFERENCES invoices(invoice_number),
    line_no         INT NOT NULL,
    description     TEXT NOT NULL,
    category        TEXT NOT NULL,
    quantity        NUMERIC(12,2) NOT NULL,
    unit            TEXT,
    unit_price      NUMERIC(12,2) NOT NULL,
    total           NUMERIC(12,2) NOT NULL
);

CREATE TABLE sales_orders (
    order_id    TEXT PRIMARY KEY,
    order_date  DATE NOT NULL,
    customer    TEXT NOT NULL,
    country     TEXT,
    product     TEXT NOT NULL,
    quantity    INT NOT NULL,
    unit_price  NUMERIC(12,2) NOT NULL,
    revenue     NUMERIC(12,2) NOT NULL
);

CREATE INDEX ON invoices (issue_date);
CREATE INDEX ON sales_orders (order_date);
