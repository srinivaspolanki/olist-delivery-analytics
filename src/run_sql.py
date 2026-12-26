"""Step 3: run every named query in sql/03-07 and save each result as a CSV."""
import re
import sys

from db import ROOT, connect, query

OUT = ROOT / "reports" / "sql_results"
FILES = ["03_data_quality.sql", "04_sales.sql", "05_delivery.sql", "06_reviews.sql", "07_sellers.sql"]


def split_queries(text: str):
    """Text before the first '-- name:' line is setup; each name starts one query."""
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return parts[0], list(zip(parts[1::2], parts[2::2]))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    show = "--show" in sys.argv
    with connect() as connection:
        for filename in FILES:
            setup, queries = split_queries((ROOT / "sql" / filename).read_text(encoding="utf-8"))
            if "CREATE" in setup:
                connection.execute(setup)
                connection.commit()
            print(f"\n{filename}")
            for name, text in queries:
                frame = query(connection, text)
                frame.to_csv(OUT / f"{name}.csv", index=False)
                print(f"  {name}: {len(frame)} rows")
                if show:
                    print(frame.head(28).to_string(index=False, max_colwidth=60), "\n")
