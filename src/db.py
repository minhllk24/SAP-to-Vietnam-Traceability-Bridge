"""Shared PostgreSQL connection helper loaded from local .env configuration."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def get_db_connection():
    """Open and return a PostgreSQL connection using variables from .env."""
    load_dotenv(PROJECT_ROOT / ".env")
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "sap_traceability_bridge"),
        user=os.getenv("POSTGRES_USER", "sap_bridge_user"),
        password=os.getenv("POSTGRES_PASSWORD", "changeme_local_only"),
    )
