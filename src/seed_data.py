"""One-command PostgreSQL 16 database reset & staging CSV seeder.

Usage:
    py src/seed_data.py --mode clean
    py src/seed_data.py --mode dirty
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_FILES = [
    PROJECT_ROOT / "sql" / "schema_staging.sql",
    PROJECT_ROOT / "sql" / "schema_canonical.sql",
]

# Deterministic load order matching sql/schema_staging.sql (12 tables)
STAGING_TABLES = [
    "stg_mara",
    "stg_marm",
    "stg_mean",
    "stg_locations",
    "stg_bp",
    "stg_mch1",
    "stg_batch_qa",
    "stg_ekko",
    "stg_afko",
    "stg_matdoc",
    "stg_likp",
    "stg_handling_unit",
]

# Columns where CSV empty string "" MUST remain '' (not NULL) because they are NOT NULL PK parts
PRESERVE_EMPTY_STRING_COLS: dict[str, set[str]] = {
    "stg_locations": {"lgort"},
}


def get_db_connection():
    """Create a PostgreSQL connection from .env configuration."""
    load_dotenv(PROJECT_ROOT / ".env")
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "sap_traceability_bridge"),
        user=os.getenv("POSTGRES_USER", "sap_bridge_user"),
        password=os.getenv("POSTGRES_PASSWORD", "changeme_local_only"),
    )


def apply_ddl(cur) -> None:
    """Execute staging and canonical DDL scripts for a clean idempotent reset."""
    for sql_path in SQL_FILES:
        if not sql_path.exists():
            raise FileNotFoundError(f"DDL file not found: {sql_path}")
        cur.execute(sql_path.read_text(encoding="utf-8"))


def normalize_row(table: str, headers: list[str], raw_row: list[str]) -> list[str | None]:
    """Convert CSV empty strings to None (SQL NULL), except PK empty-string columns."""
    preserve = PRESERVE_EMPTY_STRING_COLS.get(table, set())
    return [
        val if (val != "" or col in preserve) else None
        for col, val in zip(headers, raw_row)
    ]


def load_staging_csvs(cur, data_dir: Path) -> None:
    """Load all 12 staging CSV files into staging.stg_* tables."""
    for table in STAGING_TABLES:
        csv_path = data_dir / f"{table}.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = [normalize_row(table, headers, row) for row in reader if row]

        if not rows:
            continue

        cols_sql = ", ".join(headers)
        placeholders = ", ".join(["%s"] * len(headers))
        insert_sql = f"INSERT INTO staging.{table} ({cols_sql}) VALUES ({placeholders})"
        cur.executemany(insert_sql, rows)


def fetch_table_counts(cur) -> list[tuple[str, int]]:
    """Query actual row counts directly from PostgreSQL for all 12 staging tables."""
    counts: list[tuple[str, int]] = []
    for table in STAGING_TABLES:
        cur.execute(f"SELECT COUNT(*) FROM staging.{table}")
        counts.append((table, int(cur.fetchone()[0])))
    return counts


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Reset PostgreSQL schemas and seed SAP staging tables."
    )
    parser.add_argument(
        "--mode",
        choices=("clean", "dirty"),
        default="clean",
        help="Dataset mode to seed into staging.* (default: clean).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir = PROJECT_ROOT / "data" / f"raw_{args.mode}"
    if not data_dir.exists():
        print(f"ERROR: Data directory does not exist: {data_dir}", file=sys.stderr)
        return 1

    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                apply_ddl(cur)
                load_staging_csvs(cur, data_dir)
                counts = fetch_table_counts(cur)
    finally:
        conn.close()

    total_rows = sum(cnt for _, cnt in counts)
    print(f"=== SEED COMPLETED SUCCESSFULLY (mode={args.mode}) ===")
    print(f"Source directory: {data_dir}")
    print(f"{'Table':<28} {'Rows':>6}")
    print("-" * 36)
    for table, cnt in counts:
        print(f"staging.{table:<20} {cnt:>6}")
    print("-" * 36)
    print(f"{'TOTAL (12 staging tables)':<28} {total_rows:>6}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
