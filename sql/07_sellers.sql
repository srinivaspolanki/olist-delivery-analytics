-- 07. SELLER SCORECARD
-- Only sellers with at least 30 delivered orders, so one bad week does not decide the result.
-- Each measure is compared with the average for all delivered orders in the marketplace:
--   Needs action = at least 2 of the 3 measures are 1.5 times the average or worse
--   Watch        = 1 of the 3 measures is
--   Healthy      = none are
-- An order with several sellers counts once for each of its sellers.

CREATE OR REPLACE VIEW analytics.seller_scorecard AS
WITH seller_orders AS (
    SELECT seller_id, order_id, sum(sales) AS sales,
           bool_or(shipped_late) AS shipped_late, bool_or(is_late) AS is_late,
           max(review_score) AS review_score, bool_or(is_bad_review) AS is_bad_review
    FROM analytics.fact_order_items
    WHERE in_window AND is_delivered
    GROUP BY seller_id, order_id
),
marketplace AS (
    SELECT avg(shipped_late::int) AS shipped_late_rate, avg(is_late::int) AS late_rate,
           avg(is_bad_review::int) AS bad_review_rate
    FROM seller_orders
),
per_seller AS (
    SELECT seller_id, count(*) AS orders, sum(sales) AS sales,
           avg(shipped_late::int) AS shipped_late_rate, avg(is_late::int) AS late_rate,
           avg(is_bad_review::int) AS bad_review_rate, avg(review_score) AS avg_review
    FROM seller_orders
    GROUP BY seller_id
    HAVING count(*) >= 30
),
flagged AS (
    SELECT p.*,
           (p.shipped_late_rate >= 1.5 * m.shipped_late_rate)::int
         + (p.late_rate         >= 1.5 * m.late_rate)::int
         + (p.bad_review_rate   >= 1.5 * m.bad_review_rate)::int AS warning_flags,
           PERCENT_RANK() OVER (ORDER BY p.shipped_late_rate) AS r1,
           PERCENT_RANK() OVER (ORDER BY p.late_rate)         AS r2,
           PERCENT_RANK() OVER (ORDER BY p.bad_review_rate)   AS r3
    FROM per_seller p CROSS JOIN marketplace m
)
SELECT RANK() OVER (ORDER BY f.sales DESC) AS sales_rank,
       f.seller_id, d.seller_name, d.seller_city, d.seller_state, f.orders, f.sales,
       round(100 * f.shipped_late_rate, 1) AS shipped_late_pct,
       round(100 * f.late_rate, 1)         AS late_rate_pct,
       round(100 * f.bad_review_rate, 1)   AS bad_review_pct,
       round(f.avg_review, 2)              AS avg_review,
       round((100 * (1 - (f.r1 + f.r2 + f.r3) / 3))::numeric, 0) AS health_score,
       f.warning_flags,
       CASE WHEN f.warning_flags >= 2 THEN 'Needs action'
            WHEN f.warning_flags = 1 THEN 'Watch' ELSE 'Healthy' END AS status
FROM flagged f JOIN analytics.dim_sellers d USING (seller_id);

-- name: seller_scorecard
SELECT * FROM analytics.seller_scorecard ORDER BY sales_rank;

-- name: seller_status_summary
SELECT status, count(*) AS sellers, sum(orders) AS orders, sum(sales) AS sales,
       round(100.0 * sum(sales) / SUM(sum(sales)) OVER (), 1)            AS sales_share_pct,
       round(sum(orders * shipped_late_pct) / sum(orders), 1) AS shipped_late_pct,
       round(sum(orders * late_rate_pct) / sum(orders), 1)    AS late_rate_pct,
       round(sum(orders * bad_review_pct) / sum(orders), 1)   AS bad_review_pct
FROM analytics.seller_scorecard
GROUP BY status
ORDER BY sellers DESC;

-- name: missed_handover_concentration
-- How concentrated are missed handover deadlines among sellers?
WITH per_seller AS (
    SELECT seller_id, count(DISTINCT order_id) FILTER (WHERE shipped_late) AS missed
    FROM analytics.fact_order_items
    WHERE in_window AND is_delivered
    GROUP BY seller_id
),
ranked AS (
    SELECT missed, ROW_NUMBER() OVER (ORDER BY missed DESC, seller_id) AS n,
           SUM(missed) OVER (ORDER BY missed DESC, seller_id) AS running, SUM(missed) OVER () AS total,
           count(*) OVER () AS sellers
    FROM per_seller
)
SELECT n AS top_sellers, round(100.0 * n / sellers, 1) AS share_of_sellers_pct,
       running AS missed_deadlines, round(100.0 * running / total, 1) AS share_of_missed_pct
FROM ranked
WHERE n IN (10, 25, 50, 100, 200, 500)
ORDER BY n;
