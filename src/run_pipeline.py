"""One-command End-to-End Pipeline Runner (Phase 3 + Phase 4).

Orchestrates the full SAP-to-Vietnam Traceability Bridge data pipeline:
1. Reset PostgreSQL DDL & seed 12 staging CSVs (--mode clean | dirty)
2. Execute Data Quality Gate (DQ-01..DQ-10 -> governance.dq_exceptions)
3. Promote clean Master Data (governance.xref_* & canonical.can_batches)
4. Transform 5 CTE types, N-N Batch Genealogy & SSCC-18 Handling Units
5. Apply sql/genealogy_views.sql (Recursive Trace, Recall, Mass Balance & DQ Views)
6. Print verified Mass Balance & DQ summary directly from PostgreSQL Views

Usage:
    py -m src.run_pipeline --mode clean
    py -m src.run_pipeline --mode dirty
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from src.db import PROJECT_ROOT, get_db_connection
from src.dq.dq_validator import DEFAULT_GLN_REGISTRY, DQResult, run_dq_validation
from src.mapping.event_mapper import EventMappingSummary, run_event_mapping
from src.mapping.master_mapper import MasterMappingSummary, run_master_mapping
from src.seed_data import apply_ddl, fetch_table_counts, load_staging_csvs

GENEALOGY_VIEWS_SQL = PROJECT_ROOT / "sql" / "genealogy_views.sql"


@dataclass(frozen=True)
class PipelineRunSummary:
    """Consolidated End-to-End execution result across Phase 3 & Phase 4."""

    mode: str
    staging_rows_loaded: int
    dq_result: DQResult
    master_summary: MasterMappingSummary
    event_summary: EventMappingSummary
    prod_orders_balanced: int
    prod_orders_total: int
    prod_max_variance_kg: Decimal
    fg_batches_balanced: int
    fg_batches_total: int
    fg_produced_kg: Decimal
    fg_shipped_kg: Decimal
    fg_on_hand_kg: Decimal
    fg_max_variance_kg: Decimal


def apply_genealogy_views(cur, views_sql_path: Path = GENEALOGY_VIEWS_SQL) -> None:
    """Execute sql/genealogy_views.sql idempotently on PostgreSQL."""
    if not views_sql_path.exists():
        raise FileNotFoundError(f"Views SQL file not found: {views_sql_path}")
    cur.execute(views_sql_path.read_text(encoding="utf-8"))


def run_pipeline(
    mode: str = "clean",
    gln_registry_path: Path = DEFAULT_GLN_REGISTRY,
    views_sql_path: Path = GENEALOGY_VIEWS_SQL,
    custom_data_dir: Path | None = None,
) -> PipelineRunSummary:
    """Execute full reset -> seed -> DQ Gate -> mappers -> SQL views pipeline."""
    data_dir = custom_data_dir if custom_data_dir is not None else PROJECT_ROOT / "data" / f"raw_{mode}"
    if not data_dir.exists():
        raise FileNotFoundError(f"Dataset directory not found: {data_dir}")

    conn = get_db_connection()
    try:
        # Step 1: DDL reset + seed 12 staging tables
        with conn:
            with conn.cursor() as cur:
                apply_ddl(cur)
                load_staging_csvs(cur, data_dir)
                staging_rows = sum(cnt for _, cnt in fetch_table_counts(cur))

        # Step 2: Data Quality Gate (DQ-01..DQ-10)
        dq_result = run_dq_validation(conn, gln_registry_path=gln_registry_path)

        # Step 3: Master Data & Cross-Reference Mapper
        master_summary = run_master_mapping(
            conn, dq_result=dq_result, gln_registry_path=gln_registry_path
        )

        # Step 4: CTE Events, N-N Batch Genealogy & SSCC-18 HU Mapper
        event_summary = run_event_mapping(
            conn, dq_result=dq_result, gln_registry_path=gln_registry_path
        )

        # Step 5: Deploy Recursive Genealogy, Recall, Mass Balance & DQ Views
        with conn:
            with conn.cursor() as cur:
                apply_genealogy_views(cur, views_sql_path=views_sql_path)

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE is_balanced),
                        COUNT(*),
                        COALESCE(MAX(ABS(variance_kg)), 0.000)
                    FROM canonical.v_mass_balance_production
                    """
                )
                prod_bal, prod_tot, prod_max_var = cur.fetchone()

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE is_balanced),
                        COUNT(*),
                        COALESCE(SUM(produced_101_kg), 0.000),
                        COALESCE(SUM(shipped_601_kg), 0.000),
                        COALESCE(SUM(on_hand_sl02_kg), 0.000),
                        COALESCE(MAX(ABS(variance_kg)), 0.000)
                    FROM canonical.v_mass_balance_finished_goods
                    """
                )
                fg_bal, fg_tot, fg_prod, fg_ship, fg_onhand, fg_max_var = cur.fetchone()
    finally:
        conn.close()

    return PipelineRunSummary(
        mode=mode,
        staging_rows_loaded=staging_rows,
        dq_result=dq_result,
        master_summary=master_summary,
        event_summary=event_summary,
        prod_orders_balanced=int(prod_bal),
        prod_orders_total=int(prod_tot),
        prod_max_variance_kg=Decimal(str(prod_max_var)),
        fg_batches_balanced=int(fg_bal),
        fg_batches_total=int(fg_tot),
        fg_produced_kg=Decimal(str(fg_prod)),
        fg_shipped_kg=Decimal(str(fg_ship)),
        fg_on_hand_kg=Decimal(str(fg_onhand)),
        fg_max_variance_kg=Decimal(str(fg_max_var)),
    )


def _print_summary(s: PipelineRunSummary) -> None:
    print(f"=== SAP-TO-VIETNAM TRACEABILITY PIPELINE COMPLETED (mode={s.mode}) ===")
    print(f"1. Staging Seeded                : {s.staging_rows_loaded} rows (12 tables)")
    print(
        f"2. Data Quality Gate (DQ-01..10) : Pass Rate = {s.dq_result.overall_dq_pass_rate:.2f}% "
        f"| Exceptions = {s.dq_result.total_exceptions} "
        f"| Valid GTIN = {s.dq_result.valid_gtin_pct:.2f}% "
        f"| Valid GLN = {s.dq_result.valid_gln_pct:.2f}%"
    )
    print(
        f"3. Master & Cross-Ref Layer      : GTIN={s.master_summary.material_gtins_upserted}, "
        f"LocGLN={s.master_summary.location_glns_upserted}, "
        f"PartnerGLN={s.master_summary.partner_glns_upserted}, "
        f"Batches={s.master_summary.batches_upserted} "
        f"(ROH={s.master_summary.batches_roh}, FERT={s.master_summary.batches_fert})"
    )
    print(
        f"4. Canonical Events & Genealogy  : CTE Events={s.event_summary.events_total}, "
        f"Items={s.event_summary.event_items_total}, "
        f"Genealogy Edges={s.event_summary.genealogy_edges_total}, "
        f"Handling Units={s.event_summary.handling_units_total}"
    )
    print(
        f"5. Mass Balance (Stage 1 Prod)   : {s.prod_orders_balanced}/{s.prod_orders_total} balanced "
        f"(max |variance| = {s.prod_max_variance_kg:.3f} KG)"
    )
    print(
        f"6. Mass Balance (Stage 2 FG)     : {s.fg_batches_balanced}/{s.fg_batches_total} balanced "
        f"(Produced={s.fg_produced_kg:.3f} KG, Shipped={s.fg_shipped_kg:.3f} KG, "
        f"On-Hand SL02={s.fg_on_hand_kg:.3f} KG, max |variance| = {s.fg_max_variance_kg:.3f} KG)"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run full SAP-to-Vietnam Traceability Bridge pipeline (Phase 3 + Phase 4)."
    )
    parser.add_argument(
        "--mode",
        choices=("clean", "dirty"),
        default="clean",
        help="Staging dataset mode to run (default: clean).",
    )
    parser.add_argument(
        "--gln-registry",
        type=Path,
        default=DEFAULT_GLN_REGISTRY,
        help="Path to gln_registry.csv.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    summary = run_pipeline(mode=args.mode, gln_registry_path=args.gln_registry)
    _print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
