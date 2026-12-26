-- 02. CLEAN TABLES FOR ANALYSIS
-- Definitions used everywhere in this project:
--   sales     = product price, without freight, for orders not canceled or unavailable
--   late      = delivered on a calendar date AFTER the promised date
--   bad review= 1 or 2 stars
--   analysis window = purchases from Jan 2017 to Aug 2018 (other months are nearly empty)

DROP SCHEMA IF EXISTS analytics CASCADE;
CREATE SCHEMA analytics;

-- One coordinate per zip prefix. The median ignores stray points, and points
-- outside Brazil are removed first.
CREATE TABLE analytics.zip_location AS
SELECT geolocation_zip_code_prefix AS zip_prefix,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY geolocation_lat) AS lat,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY geolocation_lng) AS lng
FROM raw.geolocation
WHERE geolocation_lat BETWEEN -34 AND 5.5
  AND geolocation_lng BETWEEN -74 AND -34
GROUP BY geolocation_zip_code_prefix;
ALTER TABLE analytics.zip_location ADD PRIMARY KEY (zip_prefix);

-- Straight-line distance between two points in km (haversine formula)
CREATE FUNCTION analytics.distance_km(lat1 float8, lng1 float8, lat2 float8, lng2 float8)
RETURNS float8 LANGUAGE sql IMMUTABLE AS $$
    SELECT 2 * 6371 * asin(sqrt(least(1.0,
        power(sin(radians(lat2 - lat1) / 2), 2)
        + cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lng2 - lng1) / 2), 2))))
$$;

CREATE TABLE analytics.dim_sellers AS
SELECT s.seller_id,
       'Seller ' || upper(left(s.seller_id, 6)) AS seller_name,   -- sellers are anonymous
       s.seller_city, s.seller_state, z.lat, z.lng
FROM raw.sellers s
LEFT JOIN analytics.zip_location z ON z.zip_prefix = s.seller_zip_code_prefix;
ALTER TABLE analytics.dim_sellers ADD PRIMARY KEY (seller_id);

-- Readable names for the largest categories, plus the two with no translation in the source
CREATE TABLE analytics.category_names (source_name text PRIMARY KEY, category text NOT NULL);
INSERT INTO analytics.category_names VALUES
    ('beleza_saude', 'Health & beauty'),           ('relogios_presentes', 'Watches & gifts'),
    ('cama_mesa_banho', 'Bed, bath & table'),      ('esporte_lazer', 'Sports & leisure'),
    ('informatica_acessorios', 'Computer accessories'), ('moveis_decoracao', 'Furniture & decor'),
    ('fashion_bolsas_e_acessorios', 'Bags & accessories'), ('consoles_games', 'Consoles & games'),
    ('construcao_ferramentas_construcao', 'Construction tools'), ('eletrodomesticos_2', 'Home appliances 2'),
    ('pc_gamer', 'Gaming PCs'), ('portateis_cozinha_e_preparadores_de_alimentos', 'Portable kitchen appliances');

CREATE TABLE analytics.dim_products AS
SELECT p.product_id,
       COALESCE(n.category,
                upper(left(t.product_category_name_english, 1))
                    || replace(substr(t.product_category_name_english, 2), '_', ' '),
                'Unknown') AS category,
       NULLIF(p.product_weight_g, 0) AS weight_g,
       p.product_length_cm * p.product_height_cm * p.product_width_cm AS volume_cm3,
       p.product_photos_qty AS photos,
       p.product_description_lenght AS description_length
FROM raw.products p
LEFT JOIN raw.category_translation t   USING (product_category_name)
LEFT JOIN analytics.category_names n ON n.source_name = p.product_category_name;
ALTER TABLE analytics.dim_products ADD PRIMARY KEY (product_id);

-- ONE ROW PER ORDER. Items, payments and reviews are each reduced to one row
-- per order BEFORE joining, otherwise revenue would be counted more than once.
CREATE TABLE analytics.fact_orders AS
WITH items AS (
    SELECT order_id,
           count(*)                  AS n_items,
           count(DISTINCT seller_id) AS n_sellers,
           sum(price)                AS price_total,
           sum(freight_value)        AS freight_total,
           max(shipping_limit_date)  AS shipping_limit
    FROM raw.order_items
    GROUP BY order_id
),
main_item AS (                                  -- the most expensive item describes the order
    SELECT DISTINCT ON (i.order_id)
           i.order_id, i.seller_id, p.category, p.weight_g, p.volume_cm3, p.photos, p.description_length
    FROM raw.order_items i
    JOIN analytics.dim_products p USING (product_id)
    ORDER BY i.order_id, i.price DESC, i.order_item_id
),
payments AS (
    SELECT order_id,
           sum(payment_value)        AS payment_total,
           max(payment_installments) AS installments,
           (array_agg(payment_type ORDER BY payment_value DESC, payment_sequential))[1] AS payment_type
    FROM raw.order_payments
    GROUP BY order_id
),
reviews AS (                                    -- 547 orders have several reviews: keep the latest
    SELECT DISTINCT ON (order_id)
           order_id, review_score, review_creation_date
    FROM raw.order_reviews
    ORDER BY order_id, review_answer_timestamp DESC, review_id
)
SELECT o.order_id,
       c.customer_unique_id,
       o.order_status,
       o.order_purchase_timestamp                             AS purchased_at,
       date_trunc('month', o.order_purchase_timestamp)::date  AS purchase_month,
       o.order_purchase_timestamp >= '2017-01-01'
           AND o.order_purchase_timestamp < '2018-09-01'      AS in_window,
       o.order_status NOT IN ('canceled', 'unavailable')      AS is_sale,
       o.order_status = 'delivered'
           AND o.order_delivered_customer_date IS NOT NULL    AS is_delivered,
       c.customer_state,
       c.customer_city,
       m.seller_id                                            AS main_seller_id,
       s.seller_state                                         AS main_seller_state,
       m.category                                             AS main_category,
       m.weight_g, m.volume_cm3, m.photos, m.description_length,
       COALESCE(i.n_items, 0)                                 AS n_items,
       COALESCE(i.n_sellers, 0)                               AS n_sellers,
       COALESCE(i.price_total, 0)                             AS sales,
       COALESCE(i.freight_total, 0)                           AS freight,
       p.payment_total, p.payment_type, p.installments,
       analytics.distance_km(s.lat, s.lng, z.lat, z.lng)      AS distance_km,
       o.order_approved_at                                    AS approved_at,
       o.order_delivered_carrier_date                         AS shipped_at,
       o.order_delivered_customer_date                        AS delivered_at,
       o.order_estimated_delivery_date::date                  AS promised_date,
       i.shipping_limit,
       o.order_estimated_delivery_date::date - o.order_purchase_timestamp::date AS promised_days,
       -- Stage lengths are left empty when the recorded times run backwards
       CASE WHEN o.order_delivered_carrier_date >= o.order_purchase_timestamp
            THEN extract(epoch FROM o.order_delivered_carrier_date - o.order_purchase_timestamp) / 86400
       END::float8                                            AS dispatch_days,
       CASE WHEN o.order_delivered_customer_date >= o.order_delivered_carrier_date
            THEN extract(epoch FROM o.order_delivered_customer_date - o.order_delivered_carrier_date) / 86400
       END::float8                                            AS transit_days,
       extract(epoch FROM o.order_delivered_customer_date - o.order_purchase_timestamp)::float8 / 86400
                                                              AS delivery_days,
       o.order_delivered_customer_date::date - o.order_estimated_delivery_date::date AS days_late,
       o.order_delivered_customer_date::date > o.order_estimated_delivery_date::date AS is_late,
       o.order_delivered_carrier_date > i.shipping_limit      AS shipped_late,
       r.review_score,
       r.review_score <= 2                                    AS is_bad_review,
       r.review_creation_date::date                           AS survey_date,
       r.review_creation_date::date < o.order_delivered_customer_date::date AS survey_before_delivery
FROM raw.orders o
JOIN raw.customers c                  USING (customer_id)
LEFT JOIN items i                     USING (order_id)
LEFT JOIN main_item m                 USING (order_id)
LEFT JOIN payments p                  USING (order_id)
LEFT JOIN reviews r                   USING (order_id)
LEFT JOIN analytics.dim_sellers s     ON s.seller_id = m.seller_id
LEFT JOIN analytics.zip_location z    ON z.zip_prefix = c.customer_zip_code_prefix;
ALTER TABLE analytics.fact_orders ADD PRIMARY KEY (order_id);
CREATE INDEX ON analytics.fact_orders (purchase_month);

-- ONE ROW PER ITEM, for seller and category questions
CREATE TABLE analytics.fact_order_items AS
SELECT i.order_id, i.order_item_id, i.product_id, i.seller_id, p.category,
       i.price AS sales, i.freight_value AS freight,
       o.purchase_month, o.in_window, o.is_sale, o.is_delivered, o.customer_state,
       s.seller_state,
       o.is_late, o.days_late, o.review_score, o.is_bad_review, o.n_sellers,
       o.shipped_at > i.shipping_limit_date AS shipped_late
FROM raw.order_items i
JOIN analytics.fact_orders o  USING (order_id)
JOIN analytics.dim_products p USING (product_id)
JOIN analytics.dim_sellers s  USING (seller_id);
ALTER TABLE analytics.fact_order_items ADD PRIMARY KEY (order_id, order_item_id);
CREATE INDEX ON analytics.fact_order_items (seller_id);
