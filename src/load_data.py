"""Step 2: create the olist database, load the 9 CSV files, build the clean tables."""
import csv

from psycopg import sql

from db import ROOT, connect, query, run_file, settings

RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql"

# Parent tables come first so that every foreign key can be checked.
FILES = {
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}


def create_database() -> None:
    name = settings()["PGDATABASE"]
    with connect("postgres", autocommit=True) as connection:
        found = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone()
        if not found:
            connection.execute(
                sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(name))
            )
            print(f"Created database '{name}'.")


def csv_rows(path) -> int:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return sum(1 for _ in csv.reader(handle)) - 1


def load(connection) -> None:
    for table, filename in FILES.items():
        path = RAW / filename
        copy = sql.SQL("COPY raw.{} FROM STDIN WITH (FORMAT csv, HEADER true)").format(sql.Identifier(table))
        # utf-8-sig drops the hidden marker at the start of the translation file
        with connection.cursor() as cursor, open(path, encoding="utf-8-sig", newline="") as handle:
            with cursor.copy(copy) as stream:
                while chunk := handle.read(1 << 20):
                    stream.write(chunk)
        loaded = connection.execute(
            sql.SQL("SELECT count(*) FROM raw.{}").format(sql.Identifier(table))
        ).fetchone()[0]
        expected = csv_rows(path)
        if loaded != expected:
            raise SystemExit(f"{table}: loaded {loaded:,} rows but the file has {expected:,}")
        print(f"  raw.{table:<22}{loaded:>10,} rows, matches the file")
    connection.commit()


if __name__ == "__main__":
    create_database()
    with connect() as connection:
        run_file(connection, SQL / "01_schema.sql")
        load(connection)
        run_file(connection, SQL / "02_analytics_tables.sql")
        connection.commit()
        print("\nClean tables:")
        for table in ("dim_sellers", "dim_products", "fact_orders", "fact_order_items"):
            rows = query(connection, f"SELECT count(*) AS n FROM analytics.{table}").n[0]
            print(f"  analytics.{table:<18}{rows:>9,} rows")
    with connect(autocommit=True) as connection:
        connection.execute("ANALYZE")
