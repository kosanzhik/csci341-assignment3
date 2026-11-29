"""Shared database helpers for Part 2 (part2_queries.py) and Part 3 (app.py)."""
import os
from pathlib import Path

from sqlalchemy import create_engine

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_FILE = BASE_DIR / "sql" / "schema.sql"
SEED_FILE = BASE_DIR / "sql" / "seed.sql"

DEFAULT_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/confdb"


def database_url() -> str:
    """Read DATABASE_URL and normalise it to the psycopg2 SQLAlchemy dialect."""
    url = os.environ.get("DATABASE_URL", DEFAULT_URL)
    if url.startswith("postgres://"):            # form used by many hosting providers
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def get_engine(echo: bool = False):
    return create_engine(database_url(), echo=echo, pool_pre_ping=True, future=True)


def run_sql_file(conn, path: Path) -> None:
    """Execute a whole .sql script on an open SQLAlchemy connection."""
    conn.exec_driver_sql(Path(path).read_text(encoding="utf-8"))


def create_schema(engine) -> None:
    """Task 1: drop and re-create all tables, constraints and the view."""
    with engine.begin() as conn:
        run_sql_file(conn, SCHEMA_FILE)


def insert_seed_data(engine) -> None:
    """Task 2: insert the sample data."""
    with engine.begin() as conn:
        run_sql_file(conn, SEED_FILE)


def reset_database(engine) -> None:
    """Restore the initial dataset (schema + seed) in one transaction."""
    with engine.begin() as conn:
        run_sql_file(conn, SCHEMA_FILE)
        run_sql_file(conn, SEED_FILE)


if __name__ == "__main__":      # python db.py  -> restore the seed dataset
    reset_database(get_engine())
    print("Database re-created and seed data restored.")
