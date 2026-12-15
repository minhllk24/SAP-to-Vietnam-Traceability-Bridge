"""One-command Power BI Showcase Data & Star Schema Seeder (Phase 6).

Prepares a complete, authentic PostgreSQL dataset powering all 4 Power BI Dashboard pages
WITHOUT requiring a separate uvicorn server process (runs FastAPI Mock National Platform
in-process via Starlette/FastAPI TestClient backed by httpx.Client):

1. Runs run_pipeline(mode='dirty' by default; optional --mode clean):
   - Populates 16 realistic DQ exceptions across 10/10 rules for Page 1 (DQ & MDG Health).
   - Keeps canonical.* 100% clean (11 batches, 33 CTEs, 0.000 KG Mass Balance) for Pages 2 & 3.
2. Runs realistic in-process integration operations for Page 4 (Integration Monitoring):
   - Simulates temporary HTTP 503 outage on NATIONAL_TXNG -> 33 events queued (PENDING),
     while VNPC (8) & E_LABEL (6) succeed immediately.
   - Recovers NATIONAL_TXNG -> process_retry_queue(force_now=True) replays 33/33 -> SUCCEEDED.
   - Replays E_LABEL once -> generates 6 SKIPPED_409 events proving idempotency protection.
   - Resulting Audit Log: 86 calls (47 SUCCESS, 33 RETRY_503, 6 SKIPPED_409), 47/47 unique keys
     delivered (100.0%), 33/33 Retry Queue recovered (100.0%), 0 DEAD_LETTER.
3. Applies sql/bi_star_schema_views.sql to create all 14 Star Schema Views in schema `bi`.
4. Prints row counts of all 14 views + verified KPI benchmark values for Power BI reconciliation.

Usage:
    py -m src.prepare_bi_demo
    py -m src.prepare_bi_demo --mode clean
"""

from __future__ import annotations

import argparse
from pathlib import Path

from fastapi.testclient import TestClient

from src.db import PROJECT_ROOT, get_db_connection
from src.integration.destination_adapter import process_retry_queue, sync_all_targets
from src.integration.mock_national_api import (
    app as mock_app,
    suspend_startup_bootstrap,
)
from src.run_pipeline import run_pipeline

BI_STAR_SCHEMA_SQL = PROJECT_ROOT / "sql" / "bi_star_schema_views.sql"
MOCK_BASE_URL = "http://mockserver"

BI_VIEWS = (
    "dim_date",
    "dim_product",
    "dim_batch",
    "dim_partner",
    "dim_location",
    "dim_dq_rule",
    "fact_dq_exceptions",
    "kpi_dq_staging_metrics",
    "fact_cte_events",
    "fact_mass_balance_production",
    "fact_mass_balance_fg",
    "fact_recall_trace",
    "fact_integration_audit",
    "fact_retry_queue",
)


def apply_bi_star_schema(conn, sql_path: Path = BI_STAR_SCHEMA_SQL) -> None:
    """Create/reset schema bi and all 14 Power BI Star Schema Views idempotently."""
    if not sql_path.exists():
        raise FileNotFoundError(f"BI Star Schema SQL not found: {sql_path}")
    with conn:
        with conn.cursor() as cur:
            cur.execute(sql_path.read_text(encoding="utf-8"))


def prepare_bi_demo(mode: str = "dirty") -> dict[str, int]:
    """Execute full Phase 3 + 4 + 5 in-process showcase sync + BI Star Schema deployment."""
    # Step 1: Full ETL pipeline (seed -> DQ Gate -> master/event mappers -> genealogy views)
    pipeline_summary = run_pipeline(mode=mode)

    conn = get_db_connection()
    try:
        # Step 2: Realistic in-process integration workflow for Page 4 (no uvicorn needed)
        with suspend_startup_bootstrap(), TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            r_reset = client.post("/api/v1/mock-admin/reset")
            r_reset.raise_for_status()

            # 2a. Simulate HTTP 503 outage on NATIONAL_TXNG -> VNPC (8) & E_LABEL (6) succeed,
            #     NATIONAL_TXNG (33) enter integration.int_retry_queue (PENDING)
            r_fault_on = client.post(
                "/api/v1/mock-admin/fault-mode",
                json={"simulate_503": True, "target_system": "NATIONAL_TXNG"},
            )
            r_fault_on.raise_for_status()
            sync_initial = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

            # 2b. Recover NATIONAL_TXNG -> auto-retry 33/33 to SUCCEEDED with valid UIDs
            r_fault_off = client.post(
                "/api/v1/mock-admin/fault-mode",
                json={"simulate_503": False, "target_system": None},
            )
            r_fault_off.raise_for_status()
            retry_res = process_retry_queue(
                conn, base_url=MOCK_BASE_URL, client=client, force_now=True
            )

            # 2c. Controlled duplicate replay on E_LABEL -> 6 SKIPPED_409 (proves idempotency)
            replay_elabel = sync_all_targets(
                conn, base_url=MOCK_BASE_URL, client=client, targets=("E_LABEL",)
            )

        # Step 3: Deploy all 14 Star Schema views in schema `bi`
        apply_bi_star_schema(conn)

        # Step 4: Collect view counts & benchmark KPIs directly from schema `bi`
        view_counts: dict[str, int] = {}
        with conn.cursor() as cur:
            for vname in BI_VIEWS:
                cur.execute(f"SELECT COUNT(*) FROM bi.{vname}")
                view_counts[vname] = int(cur.fetchone()[0])

            cur.execute(
                """
                SELECT total_staging_records, distinct_critical_records, total_exceptions_open,
                       valid_fert_gtin_pairs, total_fert_gtin_pairs,
                       valid_registered_glns, total_registered_glns,
                       overall_dq_pass_rate_pct, valid_gtin_pct, valid_gln_pct
                FROM bi.kpi_dq_staging_metrics
                """
            )
            kpi_p1 = cur.fetchone()

            cur.execute(
                """
                SELECT SUM(input_261_kg), SUM(output_101_kg), SUM(scrap_551_kg),
                       SUM(process_loss_kg), MAX(ABS(variance_kg))
                FROM bi.fact_mass_balance_production
                """
            )
            kpi_p2_prod = cur.fetchone()

            cur.execute(
                """
                SELECT SUM(produced_101_kg), SUM(shipped_601_kg),
                       SUM(on_hand_sl02_kg), MAX(ABS(variance_kg))
                FROM bi.fact_mass_balance_fg
                """
            )
            kpi_p2_fg = cur.fetchone()

            cur.execute("SELECT COUNT(DISTINCT event_id) FROM bi.fact_cte_events")
            cte_cnt = int(cur.fetchone()[0])

            cur.execute(
                """
                SELECT sync_outcome, COUNT(*)
                FROM bi.fact_integration_audit
                GROUP BY sync_outcome
                ORDER BY sync_outcome
                """
            )
            audit_by_outcome = dict(cur.fetchall())

            cur.execute(
                """
                SELECT COUNT(DISTINCT idempotency_key) FILTER (WHERE sync_outcome = 'SUCCESS'),
                       COUNT(DISTINCT idempotency_key)
                FROM bi.fact_integration_audit
                """
            )
            uniq_ok, uniq_total = cur.fetchone()

            cur.execute(
                """
                SELECT status, COUNT(*)
                FROM bi.fact_retry_queue
                GROUP BY status
                ORDER BY status
                """
            )
            retry_by_status = dict(cur.fetchall())
    finally:
        conn.close()

    # Print executive reconciliation summary
    print(f"=== BI DEMO DATASET & STAR SCHEMA READY (mode={mode}) ===")
    print(
        f"Pipeline Staging={pipeline_summary.staging_rows_loaded} rows | "
        f"Initial Sync (503 on TXNG): OK={sync_initial.success_count}, 503={sync_initial.retry_503_count} | "
        f"Retry Worker: SUCCEEDED={retry_res.succeeded}/{retry_res.processed} | "
        f"E-Label Replay: SKIPPED_409={replay_elabel.skipped_409_count}"
    )

    print(f"\n{'BI Star Schema View (14 views)':<34} {'Rows':>6}")
    print("-" * 42)
    for vname in BI_VIEWS:
        print(f"bi.{vname:<31} {view_counts[vname]:>6}")

    print("\n=== BENCHMARK KPI VALUES FOR POWER BI RECONCILIATION ===")
    print(
        f"[Page 1 - DQ & MDG]   Staging={kpi_p1[0]} | Critical={kpi_p1[1]} | OpenExceptions={kpi_p1[2]} | "
        f"PassRate={kpi_p1[7]*100:.2f}% | ValidGTIN={kpi_p1[3]}/{kpi_p1[4]} ({kpi_p1[8]*100:.2f}%) | "
        f"ValidGLN={kpi_p1[5]}/{kpi_p1[6]} ({kpi_p1[9]*100:.2f}%)"
    )
    avg_yield = (kpi_p2_prod[1] / kpi_p2_prod[0]) * 100
    print(
        f"[Page 2 - Trace/MB]   RawInput={kpi_p2_prod[0]:.3f} KG | DriedFG={kpi_p2_fg[0]:.3f} KG | "
        f"Shipped={kpi_p2_fg[1]:.3f} KG | OnHandSL02={kpi_p2_fg[2]:.3f} KG | "
        f"AvgYield={avg_yield:.2f}% | MaxVar={max(kpi_p2_prod[4], kpi_p2_fg[3]):.3f} KG | CTEs={cte_cnt}"
    )
    total_calls = sum(audit_by_outcome.values())
    print(
        f"[Page 4 - Integr.]    TotalCalls={total_calls} {audit_by_outcome} | "
        f"FinalDelivery={uniq_ok}/{uniq_total} ({(uniq_ok/uniq_total)*100:.2f}%) | "
        f"RetryQueue={retry_by_status}"
    )
    return view_counts


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepare PostgreSQL showcase dataset & 14 BI Star Schema views for Power BI."
    )
    parser.add_argument(
        "--mode",
        choices=("dirty", "clean"),
        default="dirty",
        help="Staging dataset mode: 'dirty' (default, showcases 16 DQ exceptions on Page 1) or 'clean' (100%% clean).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    prepare_bi_demo(mode=args.mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
