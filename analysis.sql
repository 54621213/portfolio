-- SQL-first analysis of the UCI Online Retail II dataset.
-- The Python entry point loads a documented, cleaned line-item table in SQLite.

-- 1) Monthly sales, orders, buyers, and average order value.
SELECT
    strftime('%Y-%m', invoice_date) AS order_month,
    ROUND(SUM(line_revenue), 2) AS revenue,
    COUNT(DISTINCT invoice) AS orders,
    COUNT(DISTINCT customer_id) AS buyers,
    ROUND(SUM(line_revenue) / COUNT(DISTINCT invoice), 2) AS average_order_value
FROM order_lines
GROUP BY order_month
ORDER BY order_month;

-- 2) Product concentration. A description is used alongside stock code because
-- source codes can have more than one description.
SELECT
    stock_code,
    description,
    ROUND(SUM(line_revenue), 2) AS revenue,
    SUM(quantity) AS units,
    COUNT(DISTINCT invoice) AS orders
FROM order_lines
WHERE stock_code NOT IN ('POST', 'DOT', 'M', 'BANK CHARGES', 'CRUK')
GROUP BY stock_code, description
ORDER BY revenue DESC
LIMIT 20;

-- 3) Product revenue concentration and cumulative share with window functions.
WITH product_revenue AS (
    SELECT stock_code, description, SUM(line_revenue) AS revenue
    FROM order_lines
    WHERE stock_code NOT IN ('POST', 'DOT', 'M', 'BANK CHARGES', 'CRUK')
    GROUP BY stock_code, description
),
ranked AS (
    SELECT stock_code, description, revenue,
           ROW_NUMBER() OVER (ORDER BY revenue DESC) AS revenue_rank,
           SUM(revenue) OVER (ORDER BY revenue DESC
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_revenue,
           SUM(revenue) OVER () AS total_revenue
    FROM product_revenue
)
SELECT stock_code, description, ROUND(revenue, 2) AS revenue,
       revenue_rank, ROUND(1.0 * cumulative_revenue / total_revenue, 4) AS cumulative_share
FROM ranked
ORDER BY revenue_rank
LIMIT 20;

-- 4) Customer cohort retention by first-purchase month.
WITH customer_month AS (
    SELECT DISTINCT customer_id,
           date(invoice_date, 'start of month') AS activity_month
    FROM order_lines
    WHERE customer_id IS NOT NULL
),
first_month AS (
    SELECT customer_id, MIN(activity_month) AS cohort_month
    FROM customer_month GROUP BY customer_id
),
cohort_activity AS (
    SELECT f.cohort_month, m.activity_month,
           ((CAST(strftime('%Y', m.activity_month) AS INTEGER)
             - CAST(strftime('%Y', f.cohort_month) AS INTEGER)) * 12
            + CAST(strftime('%m', m.activity_month) AS INTEGER)
            - CAST(strftime('%m', f.cohort_month) AS INTEGER)) AS month_number,
           COUNT(DISTINCT m.customer_id) AS active_customers
    FROM customer_month m
    JOIN first_month f USING(customer_id)
    GROUP BY f.cohort_month, m.activity_month
),
cohort_size AS (
    SELECT cohort_month, active_customers AS cohort_customers
    FROM cohort_activity WHERE month_number = 0
)
SELECT a.cohort_month, a.month_number, s.cohort_customers,
       a.active_customers,
       ROUND(1.0 * a.active_customers / s.cohort_customers, 4) AS retention_rate
FROM cohort_activity a JOIN cohort_size s USING(cohort_month)
ORDER BY a.cohort_month, a.month_number;

-- 5) Country-level performance. The United Kingdom is kept as a meaningful
-- region segment because it dominates this source dataset.
SELECT country,
       COUNT(DISTINCT invoice) AS orders,
       COUNT(DISTINCT customer_id) AS buyers,
       ROUND(SUM(line_revenue), 2) AS revenue,
       ROUND(SUM(line_revenue) / COUNT(DISTINCT invoice), 2) AS average_order_value
FROM order_lines
GROUP BY country
HAVING COUNT(DISTINCT invoice) >= 100
ORDER BY revenue DESC;

-- 6) Repeat-purchase profile, using customer-level aggregates.
WITH customer_orders AS (
    SELECT customer_id,
           COUNT(DISTINCT invoice) AS order_count,
           SUM(line_revenue) AS lifetime_revenue
    FROM order_lines
    WHERE customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT CASE WHEN order_count = 1 THEN 'one order' ELSE 'repeat buyer' END AS segment,
       COUNT(*) AS customers,
       ROUND(AVG(lifetime_revenue), 2) AS average_observed_revenue_per_customer,
       ROUND(AVG(order_count), 2) AS average_orders
FROM customer_orders
GROUP BY segment
ORDER BY customers DESC;
