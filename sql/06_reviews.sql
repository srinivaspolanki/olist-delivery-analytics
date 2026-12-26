-- 06. REVIEW ANALYSIS (delivered orders that have a review)

-- name: review_by_delivery
SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery,
       count(*) AS reviews, round(avg(review_score), 2) AS avg_review,
       round(100.0 * avg(is_bad_review::int), 2) AS bad_review_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND review_score IS NOT NULL
GROUP BY is_late
ORDER BY 1;

-- name: review_score_mix
SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery, review_score, count(*) AS reviews,
       round(100.0 * count(*) / SUM(count(*)) OVER (PARTITION BY is_late), 1) AS share_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND review_score IS NOT NULL
GROUP BY is_late, review_score
ORDER BY 1, 2;

-- name: review_by_days_late
SELECT CASE WHEN days_late <= -15 THEN '1. 15+ days early' WHEN days_late <= -8 THEN '2. 8-14 days early'
            WHEN days_late <= -1 THEN '3. 1-7 days early'  WHEN days_late = 0 THEN '4. On the promised day'
            WHEN days_late <= 3 THEN '5. 1-3 days late'    WHEN days_late <= 7 THEN '6. 4-7 days late'
            WHEN days_late <= 14 THEN '7. 8-14 days late'  ELSE '8. 15+ days late' END AS timing,
       count(*) AS reviews, round(avg(review_score), 2) AS avg_review,
       round(100.0 * avg(is_bad_review::int), 1) AS bad_review_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND review_score IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- name: survey_timing
-- The survey goes out around the promised date, so many late customers
-- answer it while they are still waiting for the parcel.
SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery,
       CASE WHEN survey_before_delivery THEN 'Before the parcel arrived' ELSE 'After the parcel arrived' END AS survey_sent,
       count(*) AS reviews,
       round(100.0 * count(*) / SUM(count(*)) OVER (PARTITION BY is_late), 1) AS share_pct,
       round(avg(review_score), 2) AS avg_review,
       round(100.0 * avg(is_bad_review::int), 1) AS bad_review_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND review_score IS NOT NULL
GROUP BY is_late, 2
ORDER BY 1, 2;

-- name: category_reviews
SELECT main_category AS category, count(*) AS reviews, round(avg(review_score), 2) AS avg_review,
       round(100.0 * avg(is_bad_review::int), 1) AS bad_review_pct,
       round(100.0 * avg(is_late::int), 1) AS late_rate_pct
FROM analytics.fact_orders
WHERE in_window AND is_delivered AND review_score IS NOT NULL
GROUP BY main_category
HAVING count(*) >= 300
ORDER BY bad_review_pct DESC;
