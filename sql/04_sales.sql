-- 04. SALES ANALYSIS

-- name: headline_numbers
SELECT count(*)                                         AS orders,
       count(DISTINCT customer_unique_id)               AS customers,
       sum(sales)                                       AS sales,
       round(sum(sales) / count(*), 2)                  AS avg_order_value,
       round(100.0 * avg(is_late::int) FILTER (WHERE is_delivered), 2) AS late_rate_pct,
       round(avg(review_score), 2)                      AS avg_review,
       round(100.0 * avg(is_bad_review::int), 2)        AS bad_review_pct,
       round((avg(delivery_days) FILTER (WHERE is_delivered))::numeric, 1) AS avg_delivery_days
FROM analytics.fact_orders
WHERE in_window AND is_sale;

-- name: monthly_sales
-- LAG compares each month with the one before it
WITH monthly AS (
    SELECT purchase_month, count(*) AS orders, sum(sales) AS sales
    FROM analytics.fact_orders
    WHERE in_window AND is_sale
    GROUP BY purchase_month
)
SELECT purchase_month, orders, sales,
       round(sales / orders, 2) AS avg_order_value,
       round(100 * (sales / LAG(sales) OVER (ORDER BY purchase_month) - 1), 1) AS growth_pct,
       round(AVG(sales) OVER (ORDER BY purchase_month ROWS 2 PRECEDING), 0)    AS avg_last_3_months
FROM monthly
ORDER BY purchase_month;

-- name: category_sales
-- A running share shows how few categories make up most of the sales
WITH by_category AS (
    SELECT category, count(DISTINCT order_id) AS orders, sum(sales) AS sales
    FROM analytics.fact_order_items
    WHERE in_window AND is_sale
    GROUP BY category
)
SELECT RANK() OVER (ORDER BY sales DESC) AS sales_rank, category, orders, sales,
       round(100 * sales / SUM(sales) OVER (), 2) AS share_pct,
       round(100 * SUM(sales) OVER (ORDER BY sales DESC ROWS UNBOUNDED PRECEDING) / SUM(sales) OVER (), 1) AS running_share_pct
FROM by_category
ORDER BY sales_rank;

-- name: repeat_customers
WITH per_customer AS (
    SELECT customer_unique_id, count(*) AS orders, sum(sales) AS sales
    FROM analytics.fact_orders
    WHERE in_window AND is_sale
    GROUP BY customer_unique_id
)
SELECT CASE WHEN orders = 1 THEN '1 order' WHEN orders = 2 THEN '2 orders' ELSE '3 or more' END AS customer_type,
       count(*) AS customers,
       round(100.0 * count(*) / SUM(count(*)) OVER (), 2) AS customer_share_pct,
       round(100.0 * sum(sales) / SUM(sum(sales)) OVER (), 2) AS sales_share_pct
FROM per_customer
GROUP BY 1
ORDER BY 1;

-- name: repeat_after_first_order
-- Does a late FIRST order reduce the chance of buying again within 180 days?
-- Only first orders with a full 180 days of later data are compared.
WITH ordered AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY purchased_at, order_id) AS n,
           LEAD(purchased_at) OVER (PARTITION BY customer_unique_id ORDER BY purchased_at, order_id) AS next_purchase
    FROM analytics.fact_orders
    WHERE in_window AND is_sale
)
SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS first_order,
       count(*) AS customers,
       count(*) FILTER (WHERE next_purchase <= purchased_at + interval '180 days') AS bought_again,
       round(100.0 * avg((COALESCE(next_purchase <= purchased_at + interval '180 days', false))::int), 2) AS bought_again_pct
FROM ordered
WHERE n = 1 AND is_delivered AND purchased_at < timestamp '2018-09-01' - interval '180 days'
GROUP BY 1
ORDER BY 1;

-- name: payment_types
SELECT payment_type, count(*) AS orders,
       round(100.0 * count(*) / SUM(count(*)) OVER (), 1) AS order_share_pct,
       round(avg(sales), 2) AS avg_order_value, round(avg(installments), 1) AS avg_installments
FROM analytics.fact_orders
WHERE in_window AND is_sale AND payment_type IS NOT NULL
GROUP BY payment_type
ORDER BY orders DESC;
