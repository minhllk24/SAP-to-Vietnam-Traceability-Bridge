"""Master Data Mapper (Governance Cross-References & Canonical Batches).

Promotes verified clean master data from PostgreSQL staging tables and the
official GLN registry into:
- governance.xref_location_gln  (3 rows: VN01, SL01, SL02)
- governance.xref_partner_gln   (7 rows: 3 SUPPLIER + 4 CUSTOMER)
- governance.xref_material_gtin (8 rows: 4 FERT SKUs x PAC/CS)
- canonical.can_batches         (11 rows: 5 ROH + 6 FERT, retention >= HSD + 12m)

All operations are 100% idempotent (ON CONFLICT DO UPDATE) and strictly respect
the quarantine sets produced by src.dq.dq_validator.

Usage:
    py -m src.mapping.master_mapper
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from src.db import get_db_connection
from src.dq.dq_validator import DEFAULT_GLN_REGISTRY, DQResult, run_dq_validation
from src.dq.gs1_utils import (
    is_valid_batch_ai10,
    is_valid_gln13,
    is_valid_gtin,
    normalize_gtin14,
)

VALID_QA_STATUSES = frozenset({"PASSED", "FAILED", "PENDING"})


@dataclass(frozen=True)
class MasterMappingSummary:
    """Counts of clean records promoted into governance.* and canonical.can_batches."""

    dq_run_id: str
    dq_exceptions_count: int
    location_glns_upserted: int
    partner_glns_upserted: int
    material_gtins_upserted: int
    batches_upserted: int
    batches_roh: int
    batches_fert: int


def _upsert_gln_cross_references(cur, gln_registry_path: Path) -> tuple[int, int]:
    """Load and upsert valid GLN-13 entries into xref_location_gln and xref_partner_gln."""
    if not gln_registry_path.exists():
        raise FileNotFoundError(f"GLN registry not found: {gln_registry_path}")

    loc_count = 0
    partner_count = 0

    with gln_registry_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            gln = (row.get("gln_13") or "").strip()
            if not is_valid_gln13(gln):
                continue

            group = (row.get("entity_group") or "").strip().upper()
            if group == "LOCATION":
                werks = (row.get("werks") or "").strip()
                lgort = (row.get("lgort") or "").strip()
                cur.execute(
                    """
                    INSERT INTO governance.xref_location_gln (werks, lgort, gln_13)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (werks, lgort)
                    DO UPDATE SET gln_13 = EXCLUDED.gln_13
                    """,
                    (werks, lgort, gln),
                )
                loc_count += 1
            elif group == "PARTNER":
                partner_type = (row.get("partner_type") or "").strip().upper()
                partner_code = (row.get("partner_code") or "").strip()
                if partner_type not in ("SUPPLIER", "CUSTOMER") or not partner_code:
                    continue
                cur.execute(
                    """
                    INSERT INTO governance.xref_partner_gln (partner_type, partner_code, gln_13)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (partner_type, partner_code)
                    DO UPDATE SET gln_13 = EXCLUDED.gln_13
                    """,
                    (partner_type, partner_code, gln),
                )
                partner_count += 1

    return loc_count, partner_count


def _upsert_material_gtins(cur, dq_result: DQResult) -> int:
    """Promote verified FERT GTIN-13/14 records into governance.xref_material_gtin."""
    cur.execute(
        """
        SELECT e.matnr, e.meinh, e.ean11
        FROM staging.stg_mean e
        JOIN staging.stg_mara m ON m.matnr = e.matnr
        WHERE m.mtart = 'FERT'
          AND e.ean11 IS NOT NULL
          AND TRIM(e.ean11) <> ''
        ORDER BY e.matnr, e.meinh, e.is_main_gtin DESC, e.lfnum ASC
        """
    )

    seen_pairs: set[tuple[str, str]] = set()
    upserted = 0

    for matnr, meinh, raw_ean in cur.fetchall():
        pair = (matnr, meinh)
        if pair in seen_pairs or pair in dq_result.blocked_gtin_pairs:
            continue

        cleaned = raw_ean.strip()
        if not is_valid_gtin(cleaned):
            continue

        gtin_14 = normalize_gtin14(cleaned)
        gtin_type = "GTIN-13" if len(cleaned) == 13 else "GTIN-14"

        cur.execute(
            """
            INSERT INTO governance.xref_material_gtin (
                matnr, meinh, gtin_14, gtin_type, is_valid_mod10
            )
            VALUES (%s, %s, %s, %s, TRUE)
            ON CONFLICT (matnr, meinh)
            DO UPDATE SET
                gtin_14        = EXCLUDED.gtin_14,
                gtin_type      = EXCLUDED.gtin_type,
                is_valid_mod10 = EXCLUDED.is_valid_mod10
            """,
            (matnr, meinh, gtin_14, gtin_type),
        )
        seen_pairs.add(pair)
        upserted += 1

    return upserted


def _upsert_canonical_batches(cur, dq_result: DQResult) -> tuple[int, int, int]:
    """Promote verified clean ROH & FERT batches into canonical.can_batches."""
    cur.execute(
        """
        SELECT matnr, gtin_14
        FROM governance.xref_material_gtin
        WHERE meinh = 'PAC'
        """
    )
    pac_gtin_map: dict[str, str] = {matnr: gtin_14 for matnr, gtin_14 in cur.fetchall()}

    cur.execute(
        """
        SELECT b.matnr,
               b.charg,
               m.mtart,
               b.hsdat,
               b.vfdat,
               q.puc_code,
               q.cert_std,
               q.moisture_pct,
               q.qa_status
        FROM staging.stg_mch1 b
        JOIN staging.stg_mara m
          ON m.matnr = b.matnr
        LEFT JOIN staging.stg_batch_qa q
          ON q.matnr = b.matnr AND q.charg = b.charg
        ORDER BY m.mtart DESC, b.matnr, b.charg
        """
    )

    total = 0
    roh_count = 0
    fert_count = 0

    for matnr, charg, mtart, hsdat, vfdat, puc_code, cert_std, moisture_pct, qa_status in cur.fetchall():
        # Cascading quarantine filter
        if (matnr, charg) in dq_result.blocked_batches:
            continue
        if not is_valid_batch_ai10(charg):
            continue
        if vfdat <= hsdat:
            continue
        if mtart not in ("ROH", "FERT"):
            continue
        if qa_status not in VALID_QA_STATUSES:
            continue

        if mtart == "FERT":
            if (matnr, "PAC") in dq_result.blocked_gtin_pairs or matnr not in pac_gtin_map:
                continue
            gtin_14: str | None = pac_gtin_map[matnr]
        else:
            gtin_14 = None

        batch_uid = f"{matnr}#{charg}"
        cur.execute(
            """
            INSERT INTO canonical.can_batches (
                batch_uid, matnr, gtin_14, batch_ai10, mtart,
                hsdat, vfdat, retention_until_date,
                puc_code, cert_std, moisture_pct, qa_status,
                recall_status, recall_reason
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, (%s::DATE + INTERVAL '12 months')::DATE,
                %s, %s, %s, %s,
                'ACTIVE', NULL
            )
            ON CONFLICT (batch_uid)
            DO UPDATE SET
                matnr                = EXCLUDED.matnr,
                gtin_14              = EXCLUDED.gtin_14,
                batch_ai10           = EXCLUDED.batch_ai10,
                mtart                = EXCLUDED.mtart,
                hsdat                = EXCLUDED.hsdat,
                vfdat                = EXCLUDED.vfdat,
                retention_until_date = EXCLUDED.retention_until_date,
                puc_code             = EXCLUDED.puc_code,
                cert_std             = EXCLUDED.cert_std,
                moisture_pct         = EXCLUDED.moisture_pct,
                qa_status            = EXCLUDED.qa_status
            """,
            (
                batch_uid,
                matnr,
                gtin_14,
                charg,
                mtart,
                hsdat,
                vfdat,
                vfdat,
                puc_code,
                cert_std,
                moisture_pct,
                qa_status,
            ),
        )
        total += 1
        if mtart == "ROH":
            roh_count += 1
        else:
            fert_count += 1

    return total, roh_count, fert_count


def run_master_mapping(
    conn,
    dq_result: DQResult | None = None,
    gln_registry_path: Path = DEFAULT_GLN_REGISTRY,
) -> MasterMappingSummary:
    """Execute idempotent master data mapping into governance.* and canonical.can_batches."""
    if dq_result is None:
        dq_result = run_dq_validation(conn, gln_registry_path=gln_registry_path)

    with conn:
        with conn.cursor() as cur:
            loc_count, partner_count = _upsert_gln_cross_references(cur, gln_registry_path)
            gtin_count = _upsert_material_gtins(cur, dq_result)
            batches_total, batches_roh, batches_fert = _upsert_canonical_batches(cur, dq_result)

    return MasterMappingSummary(
        dq_run_id=dq_result.run_id,
        dq_exceptions_count=dq_result.total_exceptions,
        location_glns_upserted=loc_count,
        partner_glns_upserted=partner_count,
        material_gtins_upserted=gtin_count,
        batches_upserted=batches_total,
        batches_roh=batches_roh,
        batches_fert=batches_fert,
    )


def _print_summary(summary: MasterMappingSummary) -> None:
    print(f"=== MASTER MAPPING COMPLETED (dq_run_id={summary.dq_run_id}) ===")
    print(f"DQ Exceptions Logged             : {summary.dq_exceptions_count}")
    print(f"governance.xref_location_gln     : {summary.location_glns_upserted}")
    print(f"governance.xref_partner_gln      : {summary.partner_glns_upserted}")
    print(f"governance.xref_material_gtin    : {summary.material_gtins_upserted}")
    print(
        f"canonical.can_batches            : {summary.batches_upserted} "
        f"(ROH={summary.batches_roh}, FERT={summary.batches_fert})"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run SAP-to-Vietnam Master Data Mapper.")
    parser.add_argument(
        "--gln-registry",
        type=Path,
        default=DEFAULT_GLN_REGISTRY,
        help="Path to gln_registry.csv.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    conn = get_db_connection()
    try:
        summary = run_master_mapping(conn, gln_registry_path=args.gln_registry)
    finally:
        conn.close()
    _print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
