-- Views for the dashboard. Each one uses a different SQL technique.

-- 1) Monthly purchases: aggregation grouped by month
CREATE OR REPLACE VIEW v_monthly_purchases AS
SELECT
    date_trunc('month', issue_date)::date AS month,
    COUNT(*)                              AS invoices,
    SUM(subtotal)                         AS purchases_net
FROM invoices
GROUP BY 1;

-- 2) Supplier ranking: JOIN + window functions RANK() and share of total
CREATE OR REPLACE VIEW v_supplier_ranking AS
SELECT
    s.name                                                   AS supplier,
    COUNT(i.invoice_number)                                  AS invoices,
    SUM(i.subtotal)                                          AS spend_net,
    RANK() OVER (ORDER BY SUM(i.subtotal) DESC)              AS rank,
    ROUND(100 * SUM(i.subtotal) / SUM(SUM(i.subtotal)) OVER (), 1) AS share_pct
FROM suppliers s
JOIN invoices i ON i.supplier_ico = s.ico
GROUP BY s.name;

-- 3) Spend by category and month: line items joined to invoice headers
CREATE OR REPLACE VIEW v_category_spend AS
SELECT
    date_trunc('month', i.issue_date)::date AS month,
    l.category,
    SUM(l.total)                            AS spend_net
FROM invoice_lines l
JOIN invoices i ON i.invoice_number = l.invoice_number
GROUP BY 1, 2;

-- 4) Monthly margin: two sources (purchases vs. sales), FULL JOIN + running total
CREATE OR REPLACE VIEW v_monthly_margin AS
WITH sales AS (
    SELECT date_trunc('month', order_date)::date AS month, SUM(revenue) AS revenue
    FROM sales_orders GROUP BY 1
)
SELECT
    COALESCE(s.month, p.month)                          AS month,
    COALESCE(s.revenue, 0)                              AS revenue,
    COALESCE(p.purchases_net, 0)                        AS purchases_net,
    COALESCE(s.revenue, 0) - COALESCE(p.purchases_net, 0) AS margin,
    SUM(COALESCE(s.revenue, 0) - COALESCE(p.purchases_net, 0))
        OVER (ORDER BY COALESCE(s.month, p.month))      AS margin_cumulative
FROM sales s
FULL JOIN v_monthly_purchases p ON p.month = s.month;
