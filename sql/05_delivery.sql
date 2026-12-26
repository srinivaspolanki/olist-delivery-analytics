-- 05. DELIVERY ANALYSIS (delivered orders only)

-- name: monthly_late_rate
SELECT purchase_month, count(*) AS delivered_orders, sum(is_late::int) AS late_orders,
       round(100.0 * avg(is_late::int), 2)       AS late_rate_pct,
       round(avg(delivery_days)::numeric, 1)     AS avg_delivery_days,
       round(avg(promised_days), 1)              AS avg_promised_days
FROM analytics.fact_orders
WHERE in_window AND is_delivered
GROUP BY purchase_month
ORDER BY purchase_month;

-- name: state_delivery
SELECT customer_state, count(*) AS delivered_orders, sum(sales) AS sales,
       sum(is_late::int) AS late_orders,
       round(100.0 * avg(is_late::int), 2)   AS late_rate_pct,
       round(100.0 * sum(is_late::int) / SUM(sum(is_late::int)) OVER (), 1) AS share_of_late_pct,
       round(avg(delivery_days)::numeric, 1) AS avg_delivery_days,
       round(avg(review_score), 2)           AS avg_review
FROM analytics.fact_orders
WHERE in_window AND is_delivered
GROUP BY customer_state
ORDER BY late_rate_pct DESC;

-- name: route_delivery
-- Seller state to customer state, only routes with at least 200 orders
SELECT main_seller_state || ' to ' || customer_state AS route,
       count(*) AS delivered_orders, sum(is_late::int) AS late_orders,
       round(100.0 * avg(is_late::int), 2)   AS late_rate_pct,
       round(avg(delivery_days)::numeric, 1) AS avg_delivery_days,
       round(avg(distance_km)::numeric, 0)   AS avg_distance_km
FROM analytics.fact_orders
WHERE in_window AND is_delivered
GROUP BY 1
HAVING count(*) >= 200
ORDER BY late_rate_pct DESC;

-- name: stage_lengths
-- Where do late orders lose their time: before shipping, or on the road?
SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery, count(*) AS orders,
       round(avg(promised_days), 1)          AS promised_days,
       round(avg(dispatch_days)::numeric, 1) AS seller_dispatch_days,
       round(avg(transit_days)::numeric, 1)  AS carrier_transit_days,
       round(avg(delivery_days)::numeric, 1) AS total_days
FROM analytics.fact_orders
WHERE in_window AND is_delivered
GROUP BY is_late
ORDER BY 1;

-- name: late_cause
-- The seller has a deadline for handing the parcel to the carrier.
SELECT CASE WHEN shipped_late THEN 'Seller missed the handover deadline'
            ELSE 'Seller shipped on time' END AS seller_handover,
       count(*) AS orders, sum(is_late::int) AS late_orders,
       round(100.0 * avg(is_late::int), 2) AS late_rate_pct,
       round(100.0 * sum(is_late::int) / SUM(sum(is_late::int)) OVER (), 1) AS share_of_late_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND shipped_late IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- name: distance_late_rate
SELECT CASE WHEN distance_km < 100 THEN '1. Under 100 km' WHEN distance_km < 500 THEN '2. 100-499 km'
            WHEN distance_km < 1000 THEN '3. 500-999 km' WHEN distance_km < 2000 THEN '4. 1,000-1,999 km'
            ELSE '5. 2,000 km or more' END AS distance,
       count(*) AS orders, round(100.0 * avg(is_late::int), 2) AS late_rate_pct,
       round(avg(delivery_days)::numeric, 1) AS avg_delivery_days
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND distance_km IS NOT NULL
GROUP BY 1
ORDER BY 1;
