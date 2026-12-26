-- 03. DATA QUALITY CHECKS
-- Every problem found in the raw data, how big it is, and what was done about it.

-- name: data_quality
SELECT 1 AS check_no, 'Orders outside Jan 2017 - Aug 2018 (nearly empty months)' AS issue,
       count(*) FILTER (WHERE NOT in_window) AS rows_affected,
       'Left out of all analysis' AS decision
FROM analytics.fact_orders
UNION ALL
SELECT 2, 'Canceled or unavailable orders', count(*) FILTER (WHERE NOT is_sale),
       'Not counted as sales' FROM analytics.fact_orders
UNION ALL
SELECT 3, 'Status is delivered but the delivery date is missing',
       count(*) FILTER (WHERE order_status = 'delivered' AND delivered_at IS NULL),
       'Left out of delivery analysis' FROM analytics.fact_orders
UNION ALL
SELECT 4, 'Orders with no items', count(*) FILTER (WHERE n_items = 0),
       'Kept with zero sales (almost all canceled or unavailable)' FROM analytics.fact_orders
UNION ALL
SELECT 5, 'Orders with no review', count(*) FILTER (WHERE review_score IS NULL),
       'Left out of review analysis' FROM analytics.fact_orders
UNION ALL
SELECT 6, 'Orders with more than one review', count(*),
       'Latest review kept' FROM (SELECT order_id FROM raw.order_reviews GROUP BY 1 HAVING count(*) > 1) x
UNION ALL
SELECT 7, 'Review IDs shared by several orders',
       count(*), 'Review ID and order ID used together as the key'
FROM (SELECT review_id FROM raw.order_reviews GROUP BY 1 HAVING count(*) > 1) x
UNION ALL
SELECT 8, 'Shipped before purchase, or delivered before shipping',
       count(*) FILTER (WHERE shipped_at < purchased_at OR delivered_at < shipped_at),
       'That stage length left empty' FROM analytics.fact_orders
UNION ALL
SELECT 9, 'Products with no category', count(*), 'Shown as Unknown'
FROM raw.products WHERE product_category_name IS NULL
UNION ALL
SELECT 10, 'Location points outside Brazil', count(*), 'Removed before finding each zip location'
FROM raw.geolocation
WHERE geolocation_lat NOT BETWEEN -34 AND 5.5 OR geolocation_lng NOT BETWEEN -74 AND -34
UNION ALL
SELECT 11, 'Delivered ON the promised day (late if times are compared, on time if dates are)',
       count(*) FILTER (WHERE days_late = 0), 'Counted as on time' FROM analytics.fact_orders
ORDER BY check_no;
