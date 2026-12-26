"""Shared PostgreSQL helpers. Connection settings come from the .env file."""
from pathlib import Path

import pandas as pd
import psycopg

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
DEFAULTS = {
    "PGHOST": "localhost",
    "PGPORT": "5432",
    "PGUSER": "postgres",
    "PGPASSWORD": "",
    "PGDATABASE": "olist",
}


def settings() -> dict:
    values = dict(DEFAULTS)
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value
    return values


def connect(database: str | None = None, password: str | None = None, autocommit: bool = False):
    s = settings()
    return psycopg.connect(
        host=s["PGHOST"],
        port=s["PGPORT"],
        user=s["PGUSER"],
        password=s["PGPASSWORD"] if password is None else password,
        dbname=database or s["PGDATABASE"],
        connect_timeout=10,
        autocommit=autocommit,
    )


def run_file(connection, path: Path) -> None:
    """Run a .sql file that may contain several statements."""
    connection.execute(path.read_text(encoding="utf-8"))
    connection.commit()


def query(connection, sql: str, params=None) -> pd.DataFrame:
    """Run a SELECT and return a DataFrame with plain numeric types."""
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [c.name for c in cursor.description]
        numeric = [c.name for c in cursor.description if c.type_code == 1700]
        frame = pd.DataFrame(cursor.fetchall(), columns=columns)
    for column in numeric:
        frame[column] = frame[column].astype(float)
    return frame
