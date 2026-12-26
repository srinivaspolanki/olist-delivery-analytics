"""Step 6: export clean tables for Power BI as a star schema."""
import json

import pandas as pd

from db import ROOT, connect, query

OUT = ROOT / "powerbi" / "data"
STATES = {
    "AC": ("Acre", "North"), "AL": ("Alagoas", "Northeast"), "AM": ("Amazonas", "North"), "AP": ("Amapá", "North"),
    "BA": ("Bahia", "Northeast"), "CE": ("Ceará", "Northeast"), "DF": ("Distrito Federal", "Central-West"),
    "ES": ("Espírito Santo", "Southeast"), "GO": ("Goiás", "Central-West"), "MA": ("Maranhão", "Northeast"),
    "MG": ("Minas Gerais", "Southeast"), "MS": ("Mato Grosso do Sul", "Central-West"), "MT": ("Mato Grosso", "Central-West"),
    "PA": ("Pará", "North"), "PB": ("Paraíba", "Northeast"), "PE": ("Pernambuco", "Northeast"), "PI": ("Piauí", "Northeast"),
    "PR": ("Paraná", "South"), "RJ": ("Rio de Janeiro", "Southeast"), "RN": ("Rio Grande do Norte", "Northeast"),
    "RO": ("Rondônia", "North"), "RR": ("Roraima", "North"), "RS": ("Rio Grande do Sul", "South"),
    "SC": ("Santa Catarina", "South"), "SE": ("Sergipe", "Northeast"), "SP": ("São Paulo", "Southeast"), "TO": ("Tocantins", "North"),
}

ORDERS = """
SELECT order_id, purchased_at::date AS purchase_date, customer_state, payment_type,
       is_sale::int AS is_sale, is_delivered::int AS is_delivered,
       sales AS order_value, freight, n_items, n_sellers,
       CASE WHEN is_delivered THEN is_late::int END AS is_late,
       CASE WHEN is_delivered THEN days_late END AS days_late,
       CASE WHEN is_delivered THEN round(delivery_days::numeric, 1) END AS delivery_days,
       CASE WHEN is_delivered THEN round(dispatch_days::numeric, 1) END AS dispatch_days,
       CASE WHEN is_delivered THEN round(transit_days::numeric, 1) END AS transit_days,
       CASE WHEN is_delivered THEN shipped_late::int END AS shipped_late,
       CASE WHEN NOT is_delivered THEN 'Not delivered' WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery_status,
       CASE WHEN NOT is_delivered THEN 'Not delivered' WHEN days_late <= -15 THEN '15+ days early'
            WHEN days_late <= -8 THEN '8-14 days early' WHEN days_late <= -1 THEN '1-7 days early'
            WHEN days_late = 0 THEN 'On the day' WHEN days_late <= 3 THEN '1-3 days late'
            WHEN days_late <= 7 THEN '4-7 days late' WHEN days_late <= 14 THEN '8-14 days late'
            ELSE '15+ days late' END AS delivery_timing,
       CASE WHEN NOT is_delivered THEN 9 WHEN days_late <= -15 THEN 1 WHEN days_late <= -8 THEN 2
            WHEN days_late <= -1 THEN 3 WHEN days_late = 0 THEN 4 WHEN days_late <= 3 THEN 5
            WHEN days_late <= 7 THEN 6 WHEN days_late <= 14 THEN 7 ELSE 8 END AS timing_order,
       main_seller_state || ' to ' || customer_state AS route,
       review_score, is_bad_review::int AS is_bad_review,
       CASE WHEN is_delivered THEN survey_before_delivery::int END AS survey_before_delivery
FROM analytics.fact_orders WHERE in_window ORDER BY purchased_at, order_id"""

ITEMS = """
SELECT order_id, order_item_id, seller_id, category, sales, freight
FROM analytics.fact_order_items WHERE in_window ORDER BY order_id, order_item_id"""

SELLERS = """
SELECT d.seller_id, d.seller_name, initcap(d.seller_city) AS seller_city, d.seller_state,
       COALESCE(s.status, 'Under 30 orders') AS status, s.orders AS delivered_orders,
       s.shipped_late_pct, s.late_rate_pct, s.bad_review_pct, s.avg_review, s.health_score
FROM analytics.dim_sellers d LEFT JOIN analytics.seller_scorecard s USING (seller_id)
ORDER BY d.seller_id"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with connect() as connection:
        tables = {"fact_orders": query(connection, ORDERS), "fact_order_items": query(connection, ITEMS),
                  "dim_sellers": query(connection, SELLERS)}
        monthly = query(connection, """
            SELECT purchase_month AS month, sum(sales) AS actual_sales FROM analytics.fact_orders
            WHERE in_window AND is_sale GROUP BY 1 ORDER BY 1""")

    days = pd.DataFrame({"date": pd.date_range("2017-01-01", "2018-12-31")})
    tables["dim_date"] = days.assign(
        year=days["date"].dt.year, month_number=days["date"].dt.month, month_start=days["date"].dt.to_period("M").dt.start_time.dt.date,
        month_name=days["date"].dt.strftime("%b %Y"), month_order=days["date"].dt.year * 100 + days["date"].dt.month,
        weekday=days["date"].dt.day_name(), date=days["date"].dt.date)
    tables["dim_state"] = pd.DataFrame([(k, *v) for k, v in STATES.items()], columns=["state", "state_name", "region"])

    forecast = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8"))["forecast"]
    future = pd.DataFrame({"month": [f"{m}-01" for m in forecast["months"]], "forecast_sales": forecast["value"],
                           "forecast_low": forecast["low"], "forecast_high": forecast["high"]}).round(0)
    tables["sales_forecast"] = pd.concat([monthly.assign(month=monthly["month"].astype(str)), future])

    whole = ["is_late", "days_late", "shipped_late", "review_score", "is_bad_review", "survey_before_delivery"]
    tables["fact_orders"][whole] = tables["fact_orders"][whole].astype("Float64").astype("Int64")
    tables["dim_sellers"][["delivered_orders", "health_score"]] = tables["dim_sellers"][["delivered_orders", "health_score"]].astype("Float64").astype("Int64")
    for name, frame in tables.items():
        frame.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"  powerbi/data/{name + '.csv':<22}{len(frame):>8,} rows")


if __name__ == "__main__":
    main()
