"""Step 5: put the numbers from PostgreSQL and the notebook into one HTML file."""
import json

from db import ROOT, connect, query

BUCKETS = ["days_late <= -15", "days_late BETWEEN -14 AND -8", "days_late BETWEEN -7 AND -1", "days_late = 0",
           "days_late BETWEEN 1 AND 3", "days_late BETWEEN 4 AND 7", "days_late BETWEEN 8 AND 14", "days_late >= 15"]


def count(condition: str) -> str:
    return f"count(*) FILTER (WHERE {condition})"


def cube_sql() -> str:
    """One row per month and customer state, holding sums only so any filter adds up exactly."""
    reviewed = "is_delivered AND review_score IS NOT NULL"
    columns = [
        "count(*)", "round(sum(sales))::int", count("is_delivered"), count("is_delivered AND is_late"),
        count("review_score IS NOT NULL"), count("is_bad_review"), "COALESCE(sum(review_score), 0)::int",
        "COALESCE(round((sum(delivery_days) FILTER (WHERE is_delivered))::numeric), 0)::int",
    ]
    columns += [count(f"{reviewed} AND {b}") for b in BUCKETS]
    columns += [count(f"{reviewed} AND is_bad_review AND {b}") for b in BUCKETS]
    for late in ("NOT is_late", "is_late"):
        columns += [count(f"is_delivered AND {late} AND review_score = {score}") for score in range(1, 6)]
    for late in ("NOT is_late", "is_late"):
        for stage in ("dispatch_days", "transit_days"):
            columns.append(f"COALESCE(round((sum({stage}) FILTER (WHERE is_delivered AND {late}))::numeric, 1), 0)::float8")
            columns.append(count(f"is_delivered AND {late} AND {stage} IS NOT NULL"))
    listed = ", ".join(f"{c} AS c{i}" for i, c in enumerate(columns))
    return f"""SELECT to_char(purchase_month, 'YYYY-MM') AS month, customer_state AS state, {listed}
               FROM analytics.fact_orders WHERE in_window AND is_sale GROUP BY 1, 2 ORDER BY 1, 2"""


def main() -> None:
    with connect() as connection:
        cube = query(connection, cube_sql())
        categories = query(connection, """
            SELECT to_char(purchase_month, 'YYYY-MM') AS month, customer_state AS state, category,
                   round(sum(sales))::int AS sales, count(DISTINCT order_id) AS orders
            FROM analytics.fact_order_items WHERE in_window AND is_sale GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
        routes = query(connection, """
            WITH big AS (
                SELECT main_seller_state AS f, customer_state AS t FROM analytics.fact_orders
                WHERE in_window AND is_delivered GROUP BY 1, 2 HAVING count(*) >= 200)
            SELECT to_char(o.purchase_month, 'YYYY-MM') AS month, f, t, count(*) AS delivered, sum(is_late::int) AS late
            FROM analytics.fact_orders o JOIN big ON big.f = o.main_seller_state AND big.t = o.customer_state
            WHERE in_window AND is_delivered GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
        sellers = query(connection, """
            SELECT seller_name, initcap(seller_city) AS city, seller_state, orders, round(sales)::int AS sales,
                   shipped_late_pct, late_rate_pct, bad_review_pct, avg_review, health_score, status
            FROM analytics.seller_scorecard ORDER BY sales_rank""")
        concentration = query(connection, (ROOT / "sql" / "07_sellers.sql").read_text(encoding="utf-8")
                              .split("-- name: missed_handover_concentration")[1])

    months = sorted(cube["month"].unique())
    states = sorted(cube["state"].unique())
    names = sorted(categories["category"].unique())
    at = {m: i for i, m in enumerate(months)}, {s: i for i, s in enumerate(states)}, {c: i for i, c in enumerate(names)}
    data = {
        "months": months, "states": states, "categories": names,
        "cube": [[at[0][r[0]], at[1][r[1]], *r[2:]] for r in cube.itertuples(index=False, name=None)],
        "cats": [[at[0][m], at[1][s], at[2][c], v, n] for m, s, c, v, n in categories.itertuples(index=False, name=None)],
        "routes": [[at[0][m], f, at[1][t], n, int(late)] for m, f, t, n, late in routes.itertuples(index=False, name=None)],
        "sellers": sellers.to_numpy().tolist(),
        "top50": concentration.set_index("top_sellers").loc[50].to_dict(),
        "results": json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8")),
    }
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    page = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
    (ROOT / "dashboard" / "index.html").write_text(page.replace("/*DATA*/null", payload), encoding="utf-8")
    print(f"Wrote dashboard/index.html ({(ROOT / 'dashboard' / 'index.html').stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
