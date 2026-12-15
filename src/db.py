"""Shared PostgreSQL connection helper supporting local .env and Cloud DATABASE_URL."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import psycopg2
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", ""})


def build_connection_kwargs() -> dict[str, Any]:
    """Build psycopg2.connect keyword arguments from DATABASE_URL or local POSTGRES_* vars.

    Priority:
    1. ``DATABASE_URL`` (Cloud PostgreSQL such as Neon/Supabase/Render):
       - Normalizes legacy ``postgres://`` scheme to ``postgresql://``.
       - Appends ``sslmode=require`` (or ``POSTGRES_SSLMODE``) when not already
         specified in the URI and the host is non-local (or ``POSTGRES_SSLMODE`` is set).
    2. Local ``POSTGRES_HOST`` / ``POSTGRES_PORT`` / ``POSTGRES_DB`` / ``POSTGRES_USER`` /
       ``POSTGRES_PASSWORD`` fallback (100% backward-compatible with local .env).
    """
    load_dotenv(PROJECT_ROOT / ".env")

    raw_url = os.getenv("DATABASE_URL", "").strip()
    sslmode_env = os.getenv("POSTGRES_SSLMODE", "").strip()

    if raw_url:
        normalized_url = raw_url
        if normalized_url.startswith("postgres://"):
            normalized_url = "postgresql://" + normalized_url[len("postgres://") :]

        parsed = urlsplit(normalized_url)
        query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
        has_sslmode = any(k.lower() == "sslmode" for k, _ in query_pairs)

        if not has_sslmode:
            hostname = (parsed.hostname or "").lower()
            target_sslmode = sslmode_env or ("require" if hostname not in LOCAL_HOSTS else "")
            if target_sslmode:
                query_pairs.append(("sslmode", target_sslmode))
                normalized_url = urlunsplit(
                    (
                        parsed.scheme,
                        parsed.netloc,
                        parsed.path,
                        urlencode(query_pairs),
                        parsed.fragment,
                    )
                )

        return {
            "dsn": normalized_url,
            "connect_timeout": 15,
        }

    kwargs: dict[str, Any] = {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "sap_traceability_bridge"),
        "user": os.getenv("POSTGRES_USER", "sap_bridge_user"),
        "password": os.getenv("POSTGRES_PASSWORD", "changeme_local_only"),
        "connect_timeout": 15,
    }
    if sslmode_env:
        kwargs["sslmode"] = sslmode_env
    return kwargs


def get_db_connection():
    """Open and return a PostgreSQL connection using Cloud DATABASE_URL or local .env."""
    return psycopg2.connect(**build_connection_kwargs())
