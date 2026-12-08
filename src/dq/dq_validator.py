"""Data Quality Gate (DQ-01..DQ-10) for SAP-to-Vietnam Traceability Bridge.

Executes all 10 MDG/Traceability validation rules on PostgreSQL staging tables,
writes blocking exceptions into governance.dq_exceptions, and returns quarantine
keys so downstream mappers (Phase 4) promote only verified clean records.

Usage:
    py -m src.dq.dq_validator
    py -m src.dq.dq_validator --keep-previous
"""

from __future__ import annotations

import argparse
import csv
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from src.db import PROJECT_ROOT, get_db_connection
from src.dq.gs1_utils import (
    is_valid_batch_ai10,
    is_valid_gln13,
    is_valid_gtin,
    is_valid_sscc18,
    normalize_gtin14,
)

DEFAULT_GLN_REGISTRY = PROJECT_ROOT / "data" / "reference" / "gln_registry.csv"
MASS_BALANCE_TOLERANCE_KG = Decimal("0.001")
MAX_FG_MOISTURE_PCT = Decimal("15.0")

ALL_RULE_IDS = [f"DQ-{i:02d}" for i in range(1, 11)]

STAGING_TABLES = (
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
)


@dataclass(frozen=True)
class DQExceptionRecord:
    """Single Data Quality Gate violation matching governance.dq_exceptions."""

    rule_id: str
    severity: str
    source_table: str
    record_key: str
    field_name: str
    bad_value: str | None
    error_message: str


@dataclass
class DQResult:
    """Aggregated DQ Gate summary, KPIs, and quarantine sets for Phase 4 mappers."""

    run_id: str
    total_records_checked: int
    total_exceptions: int
    overall_dq_pass_rate: float
    valid_gtin_pct: float
    valid_gln_pct: float
    exceptions_by_rule: dict[str, int] = field(default_factory=dict)
    exceptions: list[DQExceptionRecord] = field(default_factory=list)
    blocked_gtin_pairs: set[tuple[str, str]] = field(default_factory=set)
    blocked_batches: set[tuple[str, str]] = field(default_factory=set)
    blocked_matdocs: set[tuple[str, str, str]] = field(default_factory=set)
    blocked_orders: set[str] = field(default_factory=set)
    blocked_hus: set[tuple[str, str, str]] = field(default_factory=set)


def _load_gln_registry(
    gln_registry_path: Path,
    exceptions: list[DQExceptionRecord],
) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str], int, int]:
    """Load and Mod-10 validate GLN-13 entries from data/reference/gln_registry.csv."""
    if not gln_registry_path.exists():
        raise FileNotFoundError(f"GLN registry not found: {gln_registry_path}")

    loc_glns: dict[tuple[str, str], str] = {}
    partner_glns: dict[tuple[str, str], str] = {}
    total_glns = 0
    valid_glns = 0

    with gln_registry_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            total_glns += 1
            gln = (row.get("gln_13") or "").strip()
            group = (row.get("entity_group") or "").strip().upper()
            werks = (row.get("werks") or "").strip()
            lgort = (row.get("lgort") or "").strip()
            ptype = (row.get("partner_type") or "").strip().upper()
            pcode = (row.get("partner_code") or "").strip()

            if not is_valid_gln13(gln):
                rkey = f"{werks}|{lgort}" if group == "LOCATION" else f"{ptype}|{pcode}"
                exceptions.append(
                    DQExceptionRecord(
                        rule_id="DQ-02",
                        severity="CRITICAL",
                        source_table="data/reference/gln_registry.csv",
                        record_key=rkey,
                        field_name="gln_13",
                        bad_value=gln or None,
                        error_message=f"Invalid GLN-13 Mod-10 check digit or length: '{gln}'.",
                    )
                )
                continue

            valid_glns += 1
            if group == "LOCATION":
                loc_glns[(werks, lgort)] = gln
            elif group == "PARTNER":
                partner_glns[(ptype, pcode)] = gln

    return loc_glns, partner_glns, valid_glns, total_glns


def _check_dq01_missing_gtin(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_gtin_pairs: set[tuple[str, str]],
) -> int:
    """DQ-01: Mandatory GTIN on all FERT (PAC & CS) pairs; ROH is exempt."""
    cur.execute(
        """
        SELECT m.matnr, u.meinh, e.ean11
        FROM staging.stg_mara m
        JOIN staging.stg_marm u ON u.matnr = m.matnr
        LEFT JOIN staging.stg_mean e
               ON e.matnr = m.matnr AND e.meinh = u.meinh
        WHERE m.mtart = 'FERT'
          AND u.meinh IN ('PAC', 'CS')
        ORDER BY m.matnr, u.meinh
        """
    )
    rows = cur.fetchall()
    seen_pairs: set[tuple[str, str]] = set()
    for matnr, meinh, ean11 in rows:
        seen_pairs.add((matnr, meinh))
        if ean11 is None or ean11.strip() == "":
            blocked_gtin_pairs.add((matnr, meinh))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-01",
                    severity="CRITICAL",
                    source_table="staging.stg_mean",
                    record_key=f"{matnr}|{meinh}",
                    field_name="ean11",
                    bad_value=ean11,
                    error_message=(
                        f"Missing mandatory GTIN (ean11) on FERT SKU '{matnr}' UoM '{meinh}'."
                    ),
                )
            )
    return len(seen_pairs)


def _check_dq02_and_dq03_gtin_and_sscc(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_gtin_pairs: set[tuple[str, str]],
    blocked_hus: set[tuple[str, str, str]],
) -> None:
    """DQ-02 (Mod-10 on GTIN & SSCC-18) and DQ-03 (Duplicate GTIN-14 across SKUs/UoMs)."""
    cur.execute(
        """
        SELECT matnr, meinh, lfnum, ean11
        FROM staging.stg_mean
        WHERE ean11 IS NOT NULL AND TRIM(ean11) <> ''
        ORDER BY matnr, meinh, lfnum
        """
    )
    gtin14_to_records: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)

    for matnr, meinh, lfnum, ean11 in cur.fetchall():
        cleaned = ean11.strip()
        if not is_valid_gtin(cleaned):
            blocked_gtin_pairs.add((matnr, meinh))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-02",
                    severity="CRITICAL",
                    source_table="staging.stg_mean",
                    record_key=f"{matnr}|{meinh}|{lfnum}",
                    field_name="ean11",
                    bad_value=cleaned,
                    error_message=(
                        f"Invalid GTIN-13/14 Mod-10 check digit or format: '{cleaned}'."
                    ),
                )
            )
        else:
            gtin14 = normalize_gtin14(cleaned)
            gtin14_to_records[gtin14].append((matnr, meinh, lfnum, cleaned))

    # DQ-03: 1 GTIN-14 mapped to > 1 distinct (matnr, meinh)
    for gtin14, recs in gtin14_to_records.items():
        distinct_pairs = {(r[0], r[1]) for r in recs}
        if len(distinct_pairs) > 1:
            for matnr, meinh, lfnum, raw_ean in recs:
                blocked_gtin_pairs.add((matnr, meinh))
                exceptions.append(
                    DQExceptionRecord(
                        rule_id="DQ-03",
                        severity="CRITICAL",
                        source_table="staging.stg_mean",
                        record_key=f"{matnr}|{meinh}|{lfnum}",
                        field_name="ean11",
                        bad_value=raw_ean,
                        error_message=(
                            f"Duplicate normalized GTIN-14 '{gtin14}' assigned to multiple "
                            f"SKU/UoM specs ({len(distinct_pairs)} specs)."
                        ),
                    )
                )

    # DQ-02 on Handling Unit SSCC-18
    cur.execute(
        """
        SELECT exidv_sscc, matnr, charg
        FROM staging.stg_handling_unit
        ORDER BY exidv_sscc, matnr, charg
        """
    )
    for sscc, matnr, charg in cur.fetchall():
        cleaned_sscc = (sscc or "").strip()
        if not is_valid_sscc18(cleaned_sscc):
            blocked_hus.add((sscc, matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-02",
                    severity="CRITICAL",
                    source_table="staging.stg_handling_unit",
                    record_key=f"{cleaned_sscc}|{matnr}|{charg}",
                    field_name="exidv_sscc",
                    bad_value=cleaned_sscc,
                    error_message=(
                        f"Invalid SSCC-18 Mod-10 check digit or length on Handling Unit: '{cleaned_sscc}'."
                    ),
                )
            )


def _check_dq04_missing_gln(
    cur,
    loc_glns: dict[tuple[str, str], str],
    partner_glns: dict[tuple[str, str], str],
    exceptions: list[DQExceptionRecord],
    blocked_matdocs: set[tuple[str, str, str]],
) -> None:
    """DQ-04: Every matdoc location (and supplier/customer) must map to a valid GLN-13."""
    cur.execute(
        """
        SELECT mblnr, mjahr, zeile, bwart, werks, lgort, umlgo, ebeln, lifnr, kunnr
        FROM staging.stg_matdoc
        ORDER BY mblnr, mjahr, zeile
        """
    )
    for mblnr, mjahr, zeile, bwart, werks, lgort, umlgo, ebeln, lifnr, kunnr in cur.fetchall():
        rkey = f"{mblnr}|{mjahr}|{zeile}"
        if lgort is None or (werks, lgort) not in loc_glns:
            blocked_matdocs.add((mblnr, mjahr, zeile))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-04",
                    severity="CRITICAL",
                    source_table="staging.stg_matdoc",
                    record_key=rkey,
                    field_name="lgort",
                    bad_value=lgort,
                    error_message=(
                        f"Location ({werks}, {lgort!r}) has no registered valid GLN-13."
                    ),
                )
            )

        if bwart == "311" and (umlgo is None or (werks, umlgo) not in loc_glns):
            blocked_matdocs.add((mblnr, mjahr, zeile))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-04",
                    severity="CRITICAL",
                    source_table="staging.stg_matdoc",
                    record_key=rkey,
                    field_name="umlgo",
                    bad_value=umlgo,
                    error_message=(
                        f"Receiving SLoc ({werks}, {umlgo!r}) on Mvt 311 has no registered GLN-13."
                    ),
                )
            )

        if bwart == "101" and ebeln and (lifnr is None or ("SUPPLIER", lifnr) not in partner_glns):
            blocked_matdocs.add((mblnr, mjahr, zeile))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-04",
                    severity="CRITICAL",
                    source_table="staging.stg_matdoc",
                    record_key=rkey,
                    field_name="lifnr",
                    bad_value=lifnr,
                    error_message=f"Supplier '{lifnr}' on PO GR 101 has no registered GLN-13.",
                )
            )

        if bwart == "601" and (kunnr is None or ("CUSTOMER", kunnr) not in partner_glns):
            blocked_matdocs.add((mblnr, mjahr, zeile))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-04",
                    severity="CRITICAL",
                    source_table="staging.stg_matdoc",
                    record_key=rkey,
                    field_name="kunnr",
                    bad_value=kunnr,
                    error_message=f"Customer '{kunnr}' on Delivery GI 601 has no registered GLN-13.",
                )
            )


def _check_dq05_batch_ai10(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_batches: set[tuple[str, str]],
    blocked_matdocs: set[tuple[str, str, str]],
    blocked_hus: set[tuple[str, str, str]],
) -> None:
    """DQ-05: Batch number (CHARG) must conform to GS1 AI (10): ^[A-Za-z0-9-]{1,20}$."""
    cur.execute("SELECT matnr, charg FROM staging.stg_mch1 ORDER BY matnr, charg")
    for matnr, charg in cur.fetchall():
        if not is_valid_batch_ai10(charg):
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-05",
                    severity="CRITICAL",
                    source_table="staging.stg_mch1",
                    record_key=f"{matnr}|{charg}",
                    field_name="charg",
                    bad_value=charg,
                    error_message=(
                        f"Batch '{charg}' violates GS1 AI (10) (must match ^[A-Za-z0-9-]{{1,20}}$)."
                    ),
                )
            )

    cur.execute(
        """
        SELECT mblnr, mjahr, zeile, matnr, charg
        FROM staging.stg_matdoc
        WHERE charg IS NOT NULL
        ORDER BY mblnr, mjahr, zeile
        """
    )
    for mblnr, mjahr, zeile, matnr, charg in cur.fetchall():
        if not is_valid_batch_ai10(charg):
            blocked_matdocs.add((mblnr, mjahr, zeile))
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-05",
                    severity="CRITICAL",
                    source_table="staging.stg_matdoc",
                    record_key=f"{mblnr}|{mjahr}|{zeile}",
                    field_name="charg",
                    bad_value=charg,
                    error_message=(
                        f"Material document batch '{charg}' violates GS1 AI (10) format/length."
                    ),
                )
            )

    cur.execute(
        "SELECT exidv_sscc, matnr, charg FROM staging.stg_handling_unit ORDER BY exidv_sscc, matnr, charg"
    )
    for sscc, matnr, charg in cur.fetchall():
        if not is_valid_batch_ai10(charg):
            blocked_hus.add((sscc, matnr, charg))
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-05",
                    severity="CRITICAL",
                    source_table="staging.stg_handling_unit",
                    record_key=f"{sscc}|{matnr}|{charg}",
                    field_name="charg",
                    bad_value=charg,
                    error_message=f"Handling Unit batch '{charg}' violates GS1 AI (10).",
                )
            )


def _check_dq06_dates(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_batches: set[tuple[str, str]],
) -> None:
    """DQ-06: qa_date >= MIN(GR 101 budat) AND vfdat > hsdat."""
    cur.execute(
        """
        SELECT q.matnr, q.charg, q.qa_date, MIN(m.budat) AS min_gr_date
        FROM staging.stg_batch_qa q
        JOIN staging.stg_matdoc m
          ON m.matnr = q.matnr
         AND m.charg = q.charg
         AND m.bwart = '101'
         AND m.erfmg > 0
        GROUP BY q.matnr, q.charg, q.qa_date
        ORDER BY q.matnr, q.charg
        """
    )
    for matnr, charg, qa_date, min_gr_date in cur.fetchall():
        if qa_date < min_gr_date:
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-06",
                    severity="CRITICAL",
                    source_table="staging.stg_batch_qa",
                    record_key=f"{matnr}|{charg}",
                    field_name="qa_date",
                    bad_value=str(qa_date),
                    error_message=(
                        f"QA inspection date ({qa_date}) precedes Goods Receipt 101 date ({min_gr_date})."
                    ),
                )
            )

    cur.execute("SELECT matnr, charg, hsdat, vfdat FROM staging.stg_mch1 ORDER BY matnr, charg")
    for matnr, charg, hsdat, vfdat in cur.fetchall():
        if vfdat <= hsdat:
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-06",
                    severity="CRITICAL",
                    source_table="staging.stg_mch1",
                    record_key=f"{matnr}|{charg}",
                    field_name="vfdat",
                    bad_value=str(vfdat),
                    error_message=(
                        f"Shelf life expiration date ({vfdat}) must be strictly after manufacture date ({hsdat})."
                    ),
                )
            )


def _check_dq07_positive_quantities(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_matdocs: set[tuple[str, str, str]],
    blocked_hus: set[tuple[str, str, str]],
) -> None:
    """DQ-07: Quantities on stg_matdoc and stg_handling_unit must be strictly > 0."""
    cur.execute(
        """
        SELECT mblnr, mjahr, zeile, erfmg
        FROM staging.stg_matdoc
        WHERE erfmg IS NULL OR erfmg <= 0
        ORDER BY mblnr, mjahr, zeile
        """
    )
    for mblnr, mjahr, zeile, erfmg in cur.fetchall():
        blocked_matdocs.add((mblnr, mjahr, zeile))
        exceptions.append(
            DQExceptionRecord(
                rule_id="DQ-07",
                severity="CRITICAL",
                source_table="staging.stg_matdoc",
                record_key=f"{mblnr}|{mjahr}|{zeile}",
                field_name="erfmg",
                bad_value=str(erfmg),
                error_message=f"Material document quantity ({erfmg}) must be strictly positive (> 0).",
            )
        )

    cur.execute(
        """
        SELECT exidv_sscc, matnr, charg, pack_qty, net_weight_kg
        FROM staging.stg_handling_unit
        WHERE pack_qty <= 0 OR net_weight_kg <= 0
        ORDER BY exidv_sscc, matnr, charg
        """
    )
    for sscc, matnr, charg, pack_qty, net_weight_kg in cur.fetchall():
        blocked_hus.add((sscc, matnr, charg))
        exceptions.append(
            DQExceptionRecord(
                rule_id="DQ-07",
                severity="CRITICAL",
                source_table="staging.stg_handling_unit",
                record_key=f"{sscc}|{matnr}|{charg}",
                field_name="pack_qty",
                bad_value=f"pack_qty={pack_qty}, net_weight_kg={net_weight_kg}",
                error_message="Handling Unit pack_qty and net_weight_kg must be > 0.",
            )
        )


def _check_dq08_order_missing_261(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_orders: set[str],
    blocked_matdocs: set[tuple[str, str, str]],
    blocked_batches: set[tuple[str, str]],
) -> None:
    """DQ-08: Every Production Order with GR FG (101) must have >= 1 GI RM (261) with batch."""
    cur.execute(
        """
        SELECT DISTINCT m101.aufnr
        FROM staging.stg_matdoc m101
        WHERE m101.bwart = '101'
          AND m101.aufnr IS NOT NULL
          AND NOT EXISTS (
              SELECT 1
              FROM staging.stg_matdoc m261
              WHERE m261.aufnr = m101.aufnr
                AND m261.bwart = '261'
                AND m261.charg IS NOT NULL
                AND TRIM(m261.charg) <> ''
          )
        ORDER BY m101.aufnr
        """
    )
    for (aufnr,) in cur.fetchall():
        blocked_orders.add(aufnr)
        exceptions.append(
            DQExceptionRecord(
                rule_id="DQ-08",
                severity="CRITICAL",
                source_table="staging.stg_matdoc",
                record_key=f"AUFNR:{aufnr}",
                field_name="aufnr",
                bad_value=aufnr,
                error_message=(
                    f"Production Order '{aufnr}' recorded FG Goods Receipt (101) without any "
                    f"Raw Material Goods Issue (261) carrying a valid input batch."
                ),
            )
        )
        cur.execute(
            "SELECT mblnr, mjahr, zeile, matnr, charg FROM staging.stg_matdoc WHERE aufnr = %s",
            (aufnr,),
        )
        for mblnr, mjahr, zeile, matnr, charg in cur.fetchall():
            blocked_matdocs.add((mblnr, mjahr, zeile))
            if charg:
                blocked_batches.add((matnr, charg))


def _check_dq09_qa_and_moisture(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_batches: set[tuple[str, str]],
    blocked_matdocs: set[tuple[str, str, str]],
) -> None:
    """DQ-09: Raw batches in 311/261 require QA PASSED + PUC; FG in 601 require QA PASSED + moisture < 15%."""
    # Check ROH in 311 / 261
    cur.execute(
        """
        SELECT DISTINCT m.matnr, m.charg, q.qa_status, q.puc_code
        FROM staging.stg_matdoc m
        JOIN staging.stg_mara ma ON ma.matnr = m.matnr
        LEFT JOIN staging.stg_batch_qa q ON q.matnr = m.matnr AND q.charg = m.charg
        WHERE ma.mtart = 'ROH'
          AND m.bwart IN ('311', '261')
          AND m.charg IS NOT NULL
        ORDER BY m.matnr, m.charg
        """
    )
    for matnr, charg, qa_status, puc_code in cur.fetchall():
        if qa_status != "PASSED" or puc_code is None or puc_code.strip() == "":
            blocked_batches.add((matnr, charg))
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-09",
                    severity="CRITICAL",
                    source_table="staging.stg_batch_qa",
                    record_key=f"{matnr}|{charg}",
                    field_name="qa_status" if qa_status != "PASSED" else "puc_code",
                    bad_value=str(qa_status if qa_status != "PASSED" else puc_code),
                    error_message=(
                        f"Raw Batch '{matnr}|{charg}' used in 311/261 failed QA/PUC gate "
                        f"(qa_status={qa_status!r}, puc_code={puc_code!r})."
                    ),
                )
            )
            cur.execute(
                """
                SELECT mblnr, mjahr, zeile FROM staging.stg_matdoc
                WHERE matnr = %s AND charg = %s AND bwart IN ('311', '261')
                """,
                (matnr, charg),
            )
            for row in cur.fetchall():
                blocked_matdocs.add(row)

    # Check FERT in 601 (Delivery Dispatch)
    cur.execute(
        """
        SELECT DISTINCT m.matnr, m.charg, q.qa_status, q.moisture_pct
        FROM staging.stg_matdoc m
        JOIN staging.stg_mara ma ON ma.matnr = m.matnr
        LEFT JOIN staging.stg_batch_qa q ON q.matnr = m.matnr AND q.charg = m.charg
        WHERE ma.mtart = 'FERT'
          AND m.bwart = '601'
          AND m.charg IS NOT NULL
        ORDER BY m.matnr, m.charg
        """
    )
    for matnr, charg, qa_status, moisture_pct in cur.fetchall():
        moisture_bad = moisture_pct is None or Decimal(str(moisture_pct)) >= MAX_FG_MOISTURE_PCT
        if qa_status != "PASSED" or moisture_bad:
            blocked_batches.add((matnr, charg))
            field_name = "qa_status" if qa_status != "PASSED" else "moisture_pct"
            bad_val = str(qa_status) if qa_status != "PASSED" else str(moisture_pct)
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-09",
                    severity="CRITICAL",
                    source_table="staging.stg_batch_qa",
                    record_key=f"{matnr}|{charg}",
                    field_name=field_name,
                    bad_value=bad_val,
                    error_message=(
                        f"Finished Batch '{matnr}|{charg}' dispatched via Mvt 601 violated QA/moisture gate "
                        f"(qa_status={qa_status!r}, moisture_pct={moisture_pct}, max < {MAX_FG_MOISTURE_PCT}%)."
                    ),
                )
            )
            cur.execute(
                """
                SELECT mblnr, mjahr, zeile FROM staging.stg_matdoc
                WHERE matnr = %s AND charg = %s AND bwart = '601'
                """,
                (matnr, charg),
            )
            for row in cur.fetchall():
                blocked_matdocs.add(row)


def _check_dq10_mass_balance(
    cur,
    exceptions: list[DQExceptionRecord],
    blocked_orders: set[str],
    blocked_matdocs: set[tuple[str, str, str]],
    blocked_batches: set[tuple[str, str]],
) -> None:
    """DQ-10: Mass Balance check on TECO orders that have both 261 and 101."""
    cur.execute(
        """
        SELECT a.aufnr,
               a.process_loss_kg,
               COALESCE(SUM(CASE WHEN d.bwart = '261' THEN d.erfmg * (u.umrez / u.umren) * m.ntgew END), 0) AS input_kg,
               COALESCE(SUM(CASE WHEN d.bwart = '101' THEN d.erfmg * (u.umrez / u.umren) * m.ntgew END), 0) AS output_kg,
               COALESCE(SUM(CASE WHEN d.bwart = '551' THEN d.erfmg * (u.umrez / u.umren) * m.ntgew END), 0) AS scrap_kg,
               COUNT(*) FILTER (WHERE d.bwart = '261') AS cnt_261,
               COUNT(*) FILTER (WHERE d.bwart = '101') AS cnt_101
        FROM staging.stg_afko a
        LEFT JOIN staging.stg_matdoc d ON d.aufnr = a.aufnr AND d.erfmg > 0
        LEFT JOIN staging.stg_mara m   ON m.matnr = d.matnr
        LEFT JOIN staging.stg_marm u   ON u.matnr = d.matnr AND u.meinh = d.erfme
        WHERE a.order_status = 'TECO'
        GROUP BY a.aufnr, a.process_loss_kg
        ORDER BY a.aufnr
        """
    )
    for aufnr, process_loss_kg, input_kg, output_kg, scrap_kg, cnt_261, cnt_101 in cur.fetchall():
        # Skip orders already missing 261 (caught by DQ-08) or without 101
        if cnt_261 == 0 or cnt_101 == 0 or aufnr in blocked_orders:
            continue
        inp = Decimal(str(input_kg))
        out = Decimal(str(output_kg))
        scr = Decimal(str(scrap_kg))
        loss = Decimal(str(process_loss_kg))
        variance = abs(inp - (out + scr + loss))
        if variance > MASS_BALANCE_TOLERANCE_KG:
            blocked_orders.add(aufnr)
            exceptions.append(
                DQExceptionRecord(
                    rule_id="DQ-10",
                    severity="CRITICAL",
                    source_table="staging.stg_afko",
                    record_key=f"AUFNR:{aufnr}",
                    field_name="process_loss_kg",
                    bad_value=f"variance={variance:.3f} KG",
                    error_message=(
                        f"Mass Balance variance on Order '{aufnr}': Input={inp:.3f} KG != "
                        f"Output({out:.3f}) + Scrap({scr:.3f}) + ProcessLoss({loss:.3f}) = "
                        f"{(out + scr + loss):.3f} KG (variance={variance:.3f} KG)."
                    ),
                )
            )
            cur.execute(
                "SELECT mblnr, mjahr, zeile, bwart, matnr, charg FROM staging.stg_matdoc WHERE aufnr = %s",
                (aufnr,),
            )
            for mblnr, mjahr, zeile, bwart, matnr, charg in cur.fetchall():
                blocked_matdocs.add((mblnr, mjahr, zeile))
                # Quarantine the unverified FG batch produced by this imbalanced order (not clean raw batch)
                if bwart == "101" and charg:
                    blocked_batches.add((matnr, charg))


def _count_total_staging_records(cur) -> int:
    total = 0
    for table in STAGING_TABLES:
        cur.execute(f"SELECT COUNT(*) FROM staging.{table}")
        total += int(cur.fetchone()[0])
    return total


def run_dq_validation(
    conn,
    gln_registry_path: Path = DEFAULT_GLN_REGISTRY,
    clear_existing: bool = True,
) -> DQResult:
    """Execute DQ-01..DQ-10 on staging.*, persist governance.dq_exceptions, and return DQResult."""
    run_id = str(uuid.uuid4())
    exceptions: list[DQExceptionRecord] = []
    blocked_gtin_pairs: set[tuple[str, str]] = set()
    blocked_batches: set[tuple[str, str]] = set()
    blocked_matdocs: set[tuple[str, str, str]] = set()
    blocked_orders: set[str] = set()
    blocked_hus: set[tuple[str, str, str]] = set()

    loc_glns, partner_glns, valid_glns, total_glns = _load_gln_registry(
        gln_registry_path, exceptions
    )

    with conn:
        with conn.cursor() as cur:
            total_records = _count_total_staging_records(cur)

            total_fert_pairs = _check_dq01_missing_gtin(cur, exceptions, blocked_gtin_pairs)
            _check_dq02_and_dq03_gtin_and_sscc(cur, exceptions, blocked_gtin_pairs, blocked_hus)
            _check_dq04_missing_gln(cur, loc_glns, partner_glns, exceptions, blocked_matdocs)
            _check_dq05_batch_ai10(
                cur, exceptions, blocked_batches, blocked_matdocs, blocked_hus
            )
            _check_dq06_dates(cur, exceptions, blocked_batches)
            _check_dq07_positive_quantities(cur, exceptions, blocked_matdocs, blocked_hus)
            _check_dq08_order_missing_261(
                cur, exceptions, blocked_orders, blocked_matdocs, blocked_batches
            )
            _check_dq09_qa_and_moisture(cur, exceptions, blocked_batches, blocked_matdocs)
            _check_dq10_mass_balance(
                cur, exceptions, blocked_orders, blocked_matdocs, blocked_batches
            )

            if clear_existing:
                cur.execute("DELETE FROM governance.dq_exceptions")

            if exceptions:
                cur.executemany(
                    """
                    INSERT INTO governance.dq_exceptions (
                        run_id, rule_id, severity, source_table, record_key,
                        field_name, bad_value, error_message
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (
                            run_id,
                            e.rule_id,
                            e.severity,
                            e.source_table,
                            e.record_key,
                            e.field_name,
                            e.bad_value,
                            e.error_message,
                        )
                        for e in exceptions
                    ],
                )

    exceptions_by_rule = {rid: 0 for rid in ALL_RULE_IDS}
    critical_keys: set[tuple[str, str]] = set()
    for exc in exceptions:
        exceptions_by_rule[exc.rule_id] = exceptions_by_rule.get(exc.rule_id, 0) + 1
        if exc.severity == "CRITICAL":
            critical_keys.add((exc.source_table, exc.record_key))

    valid_records = max(0, total_records - len(critical_keys))
    overall_pass_rate = (
        round((valid_records / total_records) * 100.0, 2) if total_records > 0 else 100.0
    )
    valid_fert_pairs = max(0, total_fert_pairs - len(blocked_gtin_pairs))
    valid_gtin_pct = (
        round((valid_fert_pairs / total_fert_pairs) * 100.0, 2)
        if total_fert_pairs > 0
        else 100.0
    )
    valid_gln_pct = (
        round((valid_glns / total_glns) * 100.0, 2) if total_glns > 0 else 100.0
    )

    return DQResult(
        run_id=run_id,
        total_records_checked=total_records,
        total_exceptions=len(exceptions),
        overall_dq_pass_rate=overall_pass_rate,
        valid_gtin_pct=valid_gtin_pct,
        valid_gln_pct=valid_gln_pct,
        exceptions_by_rule=exceptions_by_rule,
        exceptions=exceptions,
        blocked_gtin_pairs=blocked_gtin_pairs,
        blocked_batches=blocked_batches,
        blocked_matdocs=blocked_matdocs,
        blocked_orders=blocked_orders,
        blocked_hus=blocked_hus,
    )


def _print_summary(result: DQResult) -> None:
    print(f"=== DATA QUALITY GATE SUMMARY (run_id={result.run_id}) ===")
    print(f"Total Staging Records Checked : {result.total_records_checked}")
    print(f"Total Exceptions Logged       : {result.total_exceptions}")
    print(f"Overall DQ Pass Rate (%)      : {result.overall_dq_pass_rate:.2f}%")
    print(f"% Valid GTIN (FERT PAC/CS)    : {result.valid_gtin_pct:.2f}%")
    print(f"% Valid GLN (Loc & Partner)   : {result.valid_gln_pct:.2f}%")
    print("\nRule Breakdown (DQ-01..DQ-10):")
    print(f"  {'Rule ID':<10} {'Violations':>10}")
    print("  " + "-" * 22)
    for rid in ALL_RULE_IDS:
        print(f"  {rid:<10} {result.exceptions_by_rule.get(rid, 0):>10}")
    print("\nQuarantined / Blocked Keys:")
    print(f"  blocked_gtin_pairs : {len(result.blocked_gtin_pairs)} -> {sorted(result.blocked_gtin_pairs)}")
    print(f"  blocked_batches    : {len(result.blocked_batches)} -> {sorted(result.blocked_batches)}")
    print(f"  blocked_orders     : {len(result.blocked_orders)} -> {sorted(result.blocked_orders)}")
    print(f"  blocked_matdocs    : {len(result.blocked_matdocs)} -> {sorted(result.blocked_matdocs)}")
    print(f"  blocked_hus        : {len(result.blocked_hus)} -> {sorted(result.blocked_hus)}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run SAP-to-Vietnam Data Quality Gate (DQ-01..DQ-10).")
    parser.add_argument(
        "--gln-registry",
        type=Path,
        default=DEFAULT_GLN_REGISTRY,
        help="Path to gln_registry.csv.",
    )
    parser.add_argument(
        "--keep-previous",
        action="store_true",
        help="Append exceptions instead of clearing previous runs in governance.dq_exceptions.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    conn = get_db_connection()
    try:
        result = run_dq_validation(
            conn,
            gln_registry_path=args.gln_registry,
            clear_existing=not args.keep_previous,
        )
    finally:
        conn.close()
    _print_summary(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
