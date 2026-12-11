"""End-to-End Automated Test Suite for SAP-to-Vietnam Traceability Bridge (Phase 7).

Executes 18 deterministic test cases grouped into 4 Test Classes matching
docs/phase7_testing/Test_Cases_Matrix.xlsx 1:1 (UC-01..UC-04):
  1. TestGroup1HappyPathAndGenealogy     (TC_HP_01..06 — UC-01)
  2. TestGroup2DataQualityGate           (TC_DQ_01..04 — UC-02)
  3. TestGroup3IntegrationFailoverAndPrivacy (TC_INT_01..06 — UC-03)
  4. TestGroup4MockRecallDrill           (TC_REC_01..02 — UC-04)

Runs fully in-process against live PostgreSQL via src.db.get_db_connection()
and FastAPI TestClient(mock_app) — no external uvicorn daemon required.

Usage:
    py -m pytest -v tests/test_pipeline.py
"""

from __future__ import annotations

import calendar
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from src.db import PROJECT_ROOT, get_db_connection
from src.dq.dq_validator import run_dq_validation
from src.dq.gs1_utils import (
    compute_mod10_check_digit,
    is_valid_batch_ai10,
    is_valid_gln13,
    is_valid_gtin,
    is_valid_mod10,
    is_valid_sscc18,
    normalize_gtin14,
)
from src.integration.destination_adapter import (
    process_retry_queue,
    sync_all_targets,
    trigger_recall_alert,
)
from src.integration.mock_national_api import app as mock_app
from src.integration.schemas import (
    PUBLIC_FORBIDDEN_FIELDS,
    RESTRICTED_COMMERCIAL_FIELDS,
)
from src.mapping.event_mapper import run_event_mapping
from src.mapping.master_mapper import run_master_mapping
from src.run_pipeline import run_pipeline

MOCK_BASE_URL = "http://mockserver"
BI_VIEWS_SQL = PROJECT_ROOT / "sql" / "bi_star_schema_views.sql"
VN_TZ = timezone(timedelta(hours=7))


@contextmanager
def db_conn() -> Iterator[Any]:
    """Open and cleanly close a short-lived PostgreSQL connection."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


def _add_12_months(d: date) -> date:
    target_year = d.year + 1
    max_day = calendar.monthrange(target_year, d.month)[1]
    return date(target_year, d.month, min(d.day, max_day))


def _collect_json_keys(obj: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_json_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_json_keys(item))
    return keys


def _reset_integration_and_mock(client: TestClient) -> None:
    """Clear Mock National Platform memory and PostgreSQL integration.* logs."""
    resp = client.post("/api/v1/mock-admin/reset")
    assert resp.status_code == 200
    with db_conn() as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "TRUNCATE TABLE integration.int_audit_log, integration.int_retry_queue RESTART IDENTITY"
                )


def _set_mock_503(
    client: TestClient, *, simulate_503: bool, target_system: str | None = None
) -> None:
    payload: dict[str, Any] = {"simulate_503": simulate_503}
    if target_system is not None:
        payload["target_system"] = target_system
    resp = client.post("/api/v1/mock-admin/fault-mode", json=payload)
    assert resp.status_code == 200


# =============================================================================
# GROUP 1: Happy Path, GS1 Utilities, N-N Genealogy & Mass Balance (UC-01)
# =============================================================================


class TestGroup1HappyPathAndGenealogy:
    """UC-01 — End-to-End Clean Pipeline, Idempotent Mapping & Mass Balance."""

    def test_tc_hp_01_gs1_utils_unit(self) -> None:
        """TC_HP_01: Verify pure GS1 Mod-10, GTIN-14, GLN-13, SSCC-18, and AI (10) rules."""
        # Valid Mod-10 check digits
        assert compute_mod10_check_digit("893601234001") == "3"
        assert compute_mod10_check_digit("1893601234001") == "0"
        assert compute_mod10_check_digit("893601234900") == "9"
        assert compute_mod10_check_digit("08936012340000001") == "3"

        # is_valid_mod10 positive & negative
        assert is_valid_mod10("8936012340013") is True
        assert is_valid_mod10("08936012340013") is True
        assert is_valid_mod10("8936012340999") is False
        assert is_valid_mod10("ABC123") is False
        assert is_valid_mod10("5") is False

        # normalize_gtin14 left-pad & validation errors
        assert normalize_gtin14("8936012340013") == "08936012340013"
        assert normalize_gtin14("18936012340010") == "18936012340010"
        with pytest.raises(ValueError):
            normalize_gtin14("89360123400")  # too short
        with pytest.raises(ValueError):
            normalize_gtin14("893601234001X")  # non-digit

        # GTIN / GLN-13 / SSCC-18 checks
        assert is_valid_gtin("8936012340013") is True
        assert is_valid_gtin("18936012340041") is True
        assert is_valid_gtin("8936012340999") is False
        assert is_valid_gtin("893601234001") is False

        assert is_valid_gln13("8936012349009") is True
        assert is_valid_gln13("8936021010013") is True
        assert is_valid_gln13("8936012349008") is False
        assert is_valid_gln13("08936012349009") is False

        assert is_valid_sscc18("089360123400000013") is True
        assert is_valid_sscc18("089360123400000044") is True
        assert is_valid_sscc18("089360123400000999") is False
        assert is_valid_sscc18("89360123400000013") is False

        # GS1 AI (10) batch regex ^[A-Za-z0-9-]{1,20}$
        assert is_valid_batch_ai10("RM20261101R01") is True
        assert is_valid_batch_ai10("FG-2026-1104-M01") is True
        assert is_valid_batch_ai10("") is False
        assert is_valid_batch_ai10("RM@2026#ERR/LONGER_20_CHARS") is False
        assert is_valid_batch_ai10("A" * 21) is False

    def test_tc_hp_02_clean_pipeline_end_to_end(self) -> None:
        """TC_HP_02: Clean pipeline loads 103 staging rows, 0 DQ exceptions, full canonical."""
        summary = run_pipeline(mode="clean")

        assert summary.staging_rows_loaded == 103
        assert summary.dq_result.total_exceptions == 0
        assert summary.dq_result.overall_dq_pass_rate == pytest.approx(100.0)
        assert summary.master_summary.material_gtins_upserted == 8
        assert summary.master_summary.location_glns_upserted == 3
        assert summary.master_summary.partner_glns_upserted == 7
        assert summary.master_summary.batches_upserted == 11
        assert summary.master_summary.batches_roh == 5
        assert summary.master_summary.batches_fert == 6
        assert summary.event_summary.events_total == 33
        assert summary.event_summary.events_by_type == {
            "RECEIVING": 5,
            "QA_OBSERVATION": 11,
            "TRANSFORMATION": 4,
            "PACKING_TRANSFER": 9,
            "SHIPPING": 4,
        }
        assert summary.event_summary.event_items_total == 49
        assert summary.event_summary.genealogy_edges_total == 7
        assert summary.event_summary.handling_units_total == 4

    def test_tc_hp_03_mapper_idempotency_rerun(self) -> None:
        """TC_HP_03: Re-running master_mapper and event_mapper inserts 0 duplicates."""
        run_pipeline(mode="clean")

        with db_conn() as conn:
            dq_res = run_dq_validation(conn)
            master_2 = run_master_mapping(conn, dq_result=dq_res)
            event_2 = run_event_mapping(conn, dq_result=dq_res)

            assert master_2.material_gtins_upserted == 8
            assert master_2.location_glns_upserted == 3
            assert master_2.partner_glns_upserted == 7
            assert master_2.batches_upserted == 11
            assert event_2.events_inserted == 0
            assert event_2.events_total == 33
            assert event_2.event_items_total == 49
            assert event_2.genealogy_edges_total == 7
            assert event_2.handling_units_total == 4

            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM canonical.can_batches")
                assert cur.fetchone()[0] == 11
                cur.execute("SELECT COUNT(*) FROM canonical.can_cte_events")
                assert cur.fetchone()[0] == 33
                cur.execute("SELECT COUNT(*) FROM canonical.can_cte_event_items")
                assert cur.fetchone()[0] == 49
                cur.execute("SELECT COUNT(*) FROM canonical.can_batch_genealogy")
                assert cur.fetchone()[0] == 7
                cur.execute("SELECT COUNT(*) FROM canonical.can_handling_units")
                assert cur.fetchone()[0] == 4

    def test_tc_hp_04_backward_trace_merged_batch(self) -> None:
        """TC_HP_04: Backward trace resolves N->1 merged batch FG20261104M01 to 2 raw batches."""
        run_pipeline(mode="clean")

        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT rm_batch_ai10, puc_code, allocated_input_kg, allocation_ratio, aufnr
                    FROM canonical.v_backward_trace
                    WHERE fg_batch_uid = 'FG-DF-MIX-500G#FG20261104M01'
                    ORDER BY rm_batch_ai10
                    """
                )
                rows = cur.fetchall()

        assert len(rows) == 2
        by_rm = {r[0]: r for r in rows}
        assert set(by_rm.keys()) == {"RM20261103R03", "RM20261103W02"}
        assert by_rm["RM20261103R03"][1] == "VN-LAOT-0045"
        assert by_rm["RM20261103W02"][1] == "VN-LAOT-0112"
        assert by_rm["RM20261103R03"][2] == Decimal("300.000")
        assert by_rm["RM20261103W02"][2] == Decimal("300.000")
        assert sum(r[3] for r in rows) == Decimal("1.000000")
        assert all(r[4] == "10000452" for r in rows)

    def test_tc_hp_05_forward_trace_split_batch(self) -> None:
        """TC_HP_05: Forward trace resolves 1->N split batch RM20261101R01 incl. unsold SL02."""
        run_pipeline(mode="clean")

        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT fg_batch_ai10, dispatch_status, batch_produced_kg,
                           batch_total_shipped_kg, batch_on_hand_sl02_kg,
                           customer_code, vbeln, TRIM(sscc_18)
                    FROM canonical.v_forward_trace_recall
                    WHERE rm_batch_uid = 'RM-DF-RED-FRESH#RM20261101R01'
                    ORDER BY fg_batch_ai10
                    """
                )
                rows = cur.fetchall()

        assert len(rows) == 2
        by_fg = {r[0]: r for r in rows}
        assert set(by_fg.keys()) == {"FG20261103R01", "FG20261103R02"}

        r01 = by_fg["FG20261103R01"]
        assert r01[1] == "PARTIALLY_SHIPPED"
        assert r01[2] == Decimal("60.000")
        assert r01[3] == Decimal("50.000")
        assert r01[4] == Decimal("10.000")
        assert r01[5] == "CUS-VN-001"
        assert r01[6] == "80000501"
        assert r01[7] == "089360123400000013"

        r02 = by_fg["FG20261103R02"]
        assert r02[1] == "IN_STOCK_SL02"
        assert r02[2] == Decimal("60.000")
        assert r02[3] == Decimal("0.000")
        assert r02[4] == Decimal("60.000")
        assert r02[5] is None
        assert r02[6] is None
        assert r02[7] is None

    def test_tc_hp_06_dual_stage_mass_balance_and_retention(self) -> None:
        """TC_HP_06: Verify 0.000 KG variance across Stage 1 & 2 and >= HSD+12m retention."""
        run_pipeline(mode="clean")

        with db_conn() as conn:
            with conn.cursor() as cur:
                # Stage 1 Production Mass Balance
                cur.execute(
                    """
                    SELECT COUNT(*), COUNT(*) FILTER (WHERE is_balanced),
                           SUM(input_261_kg), SUM(output_101_kg),
                           SUM(scrap_551_kg), SUM(process_loss_kg),
                           MAX(ABS(variance_kg))
                    FROM canonical.v_mass_balance_production
                    """
                )
                p_cnt, p_bal, p_in, p_out, p_scrap, p_loss, p_max_var = cur.fetchone()
                assert p_cnt == 4
                assert p_bal == 4
                assert p_in == Decimal("3600.000")
                assert p_out == Decimal("430.000")
                assert p_scrap == Decimal("275.000")
                assert p_loss == Decimal("2895.000")
                assert p_in == p_out + p_scrap + p_loss
                assert p_max_var == Decimal("0.000")

                # Stage 2 Finished Goods Mass Balance
                cur.execute(
                    """
                    SELECT COUNT(*), COUNT(*) FILTER (WHERE is_balanced),
                           SUM(produced_101_kg), SUM(shipped_601_kg),
                           SUM(on_hand_sl02_kg), SUM(fg_scrap_kg),
                           MAX(ABS(variance_kg))
                    FROM canonical.v_mass_balance_finished_goods
                    """
                )
                f_cnt, f_bal, f_prod, f_ship, f_onhand, f_scrap, f_max_var = cur.fetchone()
                assert f_cnt == 6
                assert f_bal == 6
                assert f_prod == Decimal("430.000")
                assert f_ship == Decimal("250.000")
                assert f_onhand == Decimal("180.000")
                assert f_scrap == Decimal("0.000")
                assert f_prod == f_ship + f_onhand + f_scrap
                assert f_max_var == Decimal("0.000")

                # Legal Retention Policy (Decree 37/2026 Art. 53 Cl. 3)
                cur.execute(
                    "SELECT batch_uid, vfdat, retention_until_date FROM canonical.can_batches"
                )
                batches = cur.fetchall()
                assert len(batches) == 11
                for _, vfdat, ret_date in batches:
                    assert ret_date >= _add_12_months(vfdat)


# =============================================================================
# GROUP 2: Data Quality Gate, Quarantine Isolation & BI Star Schema (UC-02)
# =============================================================================


class TestGroup2DataQualityGate:
    """UC-02 — DQ-01..DQ-10 Detection, Zero False Positives & BI Hygiene."""

    def test_tc_dq_01_dirty_catches_all_10_rules(self) -> None:
        """TC_DQ_01: Dirty mode loads 139 rows and logs 16 exceptions across DQ-01..DQ-10."""
        summary = run_pipeline(mode="dirty")

        assert summary.staging_rows_loaded == 139
        assert summary.dq_result.total_exceptions == 16

        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*), COUNT(DISTINCT rule_id) FROM governance.dq_exceptions")
                total_ex, distinct_rules = cur.fetchone()
                cur.execute("SELECT DISTINCT rule_id FROM governance.dq_exceptions ORDER BY rule_id")
                found_rules = [r[0] for r in cur.fetchall()]

        assert total_ex == 16
        assert distinct_rules == 10
        assert found_rules == [f"DQ-{i:02d}" for i in range(1, 11)]

    def test_tc_dq_02_zero_false_positives_on_clean_baseline(self) -> None:
        """TC_DQ_02: Every flagged record_key belongs strictly to isolated fault fixtures."""
        run_pipeline(mode="dirty")

        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT rule_id, source_table, record_key FROM governance.dq_exceptions")
                rows = cur.fetchall()

        assert len(rows) == 16
        fault_markers = ("ERR", "4900009", "1000049", "089360123400000999")
        for rule_id, source_table, record_key in rows:
            assert any(marker in record_key for marker in fault_markers), (
                f"False positive on clean record: {rule_id} | {source_table} | {record_key}"
            )

    def test_tc_dq_03_quarantine_isolation_canonical_unchanged(self) -> None:
        """TC_DQ_03: Dirty mode canonical tables & Mass Balance match clean mode byte-for-byte."""
        clean_summary = run_pipeline(mode="clean")
        dirty_summary = run_pipeline(mode="dirty")

        assert dirty_summary.master_summary.material_gtins_upserted == 8
        assert dirty_summary.master_summary.location_glns_upserted == 3
        assert dirty_summary.master_summary.partner_glns_upserted == 7
        assert dirty_summary.master_summary.batches_upserted == 11
        assert dirty_summary.event_summary.events_total == 33
        assert dirty_summary.event_summary.event_items_total == 49
        assert dirty_summary.event_summary.genealogy_edges_total == 7
        assert dirty_summary.event_summary.handling_units_total == 4

        assert dirty_summary.prod_orders_balanced == clean_summary.prod_orders_balanced == 4
        assert dirty_summary.prod_max_variance_kg == Decimal("0.000")
        assert dirty_summary.fg_batches_balanced == clean_summary.fg_batches_balanced == 6
        assert dirty_summary.fg_produced_kg == clean_summary.fg_produced_kg == Decimal("430.000")
        assert dirty_summary.fg_shipped_kg == clean_summary.fg_shipped_kg == Decimal("250.000")
        assert dirty_summary.fg_on_hand_kg == clean_summary.fg_on_hand_kg == Decimal("180.000")
        assert dirty_summary.fg_max_variance_kg == Decimal("0.000")

    def test_tc_dq_04_bi_star_schema_anti_double_count_and_privacy(self) -> None:
        """TC_DQ_04: BI Star Schema deploys 14 views, 0 restricted cols, anti-double-count 70 KG."""
        run_pipeline(mode="dirty")

        with db_conn() as conn:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(BI_VIEWS_SQL.read_text(encoding="utf-8"))

            with conn.cursor() as cur:
                # 14 BI Views check
                cur.execute(
                    "SELECT table_name FROM information_schema.views WHERE table_schema = 'bi'"
                )
                bi_views = [r[0] for r in cur.fetchall()]
                assert len(bi_views) == 14

                # Privacy Hygiene: 0 restricted columns or definitions
                cur.execute(
                    """
                    SELECT table_name, column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'bi'
                      AND column_name IN ('unit_price_vnd', 'contract_value_vnd')
                    """
                )
                assert cur.fetchall() == []

                cur.execute(
                    """
                    SELECT viewname
                    FROM pg_views
                    WHERE schemaname = 'bi'
                      AND (
                        definition ILIKE '%unit_price_vnd%'
                        OR definition ILIKE '%contract_value_vnd%'
                      )
                    """
                )
                assert cur.fetchall() == []

                # Anti-Double-Counting verification on N->1 merged batch (RM20261103R03 + W02)
                cur.execute(
                    """
                    SELECT
                        COUNT(*) AS raw_rows,
                        COUNT(DISTINCT fg_batch_uid) AS distinct_fg_batches,
                        SUM(dedup.produced_kg) AS dedup_produced_kg,
                        SUM(dedup.on_hand_kg) AS dedup_on_hand_kg,
                        SUM(dedup.shipped_kg) AS dedup_shipped_kg
                    FROM (
                        SELECT
                            fg_batch_uid,
                            MAX(batch_produced_kg) AS produced_kg,
                            MAX(batch_on_hand_sl02_kg) AS on_hand_kg,
                            MAX(batch_total_shipped_kg) AS shipped_kg
                        FROM bi.fact_recall_trace
                        WHERE rm_batch_ai10 IN ('RM20261103R03', 'RM20261103W02')
                        GROUP BY fg_batch_uid
                    ) AS dedup
                    CROSS JOIN (
                        SELECT COUNT(*) AS raw_cnt
                        FROM bi.fact_recall_trace
                        WHERE rm_batch_ai10 IN ('RM20261103R03', 'RM20261103W02')
                    ) AS raw_check
                    """
                )
                _, distinct_fg, dedup_prod, dedup_onhand, dedup_ship = cur.fetchone()
                cur.execute(
                    """
                    SELECT COUNT(*)
                    FROM bi.fact_recall_trace
                    WHERE rm_batch_ai10 IN ('RM20261103R03', 'RM20261103W02')
                    """
                )
                raw_cnt = cur.fetchone()[0]

        assert raw_cnt == 2
        assert distinct_fg == 1
        assert dedup_prod == Decimal("70.000")
        assert dedup_onhand == Decimal("10.000")
        assert dedup_ship == Decimal("60.000")


# =============================================================================
# GROUP 3: Integration Failover (409 / 503 / DLQ) & Data Privacy (UC-03)
# =============================================================================


class TestGroup3IntegrationFailoverAndPrivacy:
    """UC-03 — Mock National Platform Sync, Idempotency 409, Retry 503, DLQ & Privacy."""

    def test_tc_int_01_happy_path_sync_and_uid_issuance(self) -> None:
        """TC_INT_01: Happy path syncs 47 messages, issues 33 UIDs, exposes public E-Label."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            with db_conn() as conn:
                sync = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

            assert sync.total_sent == 47
            assert sync.success_count == 47
            assert sync.by_target["VNPC"]["SUCCESS"] == 8
            assert sync.by_target["NATIONAL_TXNG"]["SUCCESS"] == 33
            assert sync.by_target["E_LABEL"]["SUCCESS"] == 6

            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT COUNT(*)
                        FROM integration.int_audit_log
                        WHERE target_system = 'NATIONAL_TXNG'
                          AND sync_outcome = 'SUCCESS'
                          AND returned_uid_link LIKE 'https://id.txng.gov.vn/%'
                        """
                    )
                    assert cur.fetchone()[0] == 33

            # Decree 37 Art. 52 Cl. 6: No-login public consumer E-Label lookup
            resp = client.get("/api/v1/e-label/08936012340044/FG20261104M01")
            assert resp.status_code == 200
            label = resp.json()
            assert label["product_image_url"].startswith("https://")
            assert label["applied_standard"]
            assert sorted(label["puc_codes"]) == ["VN-LAOT-0045", "VN-LAOT-0112"]
            assert label["recall_status"] == "ACTIVE"

    def test_tc_int_02_idempotency_409_duplicate_blocked(self) -> None:
        """TC_INT_02: Duplicate replay (ERR-11) returns 47 SKIPPED_409 without duplicating target."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            with db_conn() as conn:
                first = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)
                second = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

            assert first.success_count == 47
            assert second.total_sent == 47
            assert second.skipped_409_count == 47
            assert second.success_count == 0

            health = client.get("/health").json()
            assert health["counts"]["vnpc_products"] == 8
            assert health["counts"]["cte_events"] == 33
            assert health["counts"]["e_labels"] == 6

            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT sync_outcome, COUNT(*)
                        FROM integration.int_audit_log
                        WHERE idempotency_key = 'CTE-TRANSFORMATION-10000451::NATIONAL_TXNG'
                        GROUP BY sync_outcome
                        """
                    )
                    outcomes = dict(cur.fetchall())
            assert outcomes == {"SUCCESS": 1, "SKIPPED_409": 1}

    def test_tc_int_03_http_503_retry_queue_recovery(self) -> None:
        """TC_INT_03: HTTP 503 outage (ERR-12) queues 33 PENDING and recovers 33/33 SUCCEEDED."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            try:
                _set_mock_503(client, simulate_503=True, target_system="NATIONAL_TXNG")
                with db_conn() as conn:
                    outage_sync = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

                assert outage_sync.success_count == 14  # 8 VNPC + 6 E_LABEL
                assert outage_sync.retry_503_count == 33

                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT COUNT(*) FROM integration.int_retry_queue WHERE status = 'PENDING'"
                        )
                        assert cur.fetchone()[0] == 33

                _set_mock_503(client, simulate_503=False)
                with db_conn() as conn:
                    retry_res = process_retry_queue(
                        conn, base_url=MOCK_BASE_URL, client=client, force_now=True
                    )

                assert retry_res.processed == 33
                assert retry_res.succeeded == 33
                assert retry_res.still_pending == 0
                assert retry_res.dead_lettered == 0

                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT status, COUNT(*) FROM integration.int_retry_queue GROUP BY status"
                        )
                        assert dict(cur.fetchall()) == {"SUCCEEDED": 33}

                health = client.get("/health").json()
                assert health["counts"]["cte_events"] == 33
            finally:
                _set_mock_503(client, simulate_503=False)

    def test_tc_int_04_dead_letter_queue_max_retries(self) -> None:
        """TC_INT_04: Persistent HTTP 503 transitions all 33 queued messages to DEAD_LETTER."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            try:
                _set_mock_503(client, simulate_503=True, target_system="NATIONAL_TXNG")
                with db_conn() as conn:
                    sync = sync_all_targets(
                        conn,
                        base_url=MOCK_BASE_URL,
                        client=client,
                        targets=("NATIONAL_TXNG",),
                    )
                    assert sync.retry_503_count == 33

                    r1 = process_retry_queue(
                        conn, base_url=MOCK_BASE_URL, client=client, force_now=True
                    )
                    r2 = process_retry_queue(
                        conn, base_url=MOCK_BASE_URL, client=client, force_now=True
                    )
                    r3 = process_retry_queue(
                        conn, base_url=MOCK_BASE_URL, client=client, force_now=True
                    )

                assert r1.still_pending == 33 and r1.dead_lettered == 0
                assert r2.still_pending == 33 and r2.dead_lettered == 0
                assert r3.still_pending == 0 and r3.dead_lettered == 33

                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            SELECT status, retry_count, COUNT(*)
                            FROM integration.int_retry_queue
                            GROUP BY status, retry_count
                            """
                        )
                        assert cur.fetchall() == [("DEAD_LETTER", 3, 33)]
            finally:
                _set_mock_503(client, simulate_503=False)

    def test_tc_int_05_privacy_guard_and_422_rejection(self) -> None:
        """TC_INT_05: Audit JSONB contains 0 forbidden fields; extra='forbid' rejects 422."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            with db_conn() as conn:
                sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT target_system, request_payload_sanitized FROM integration.int_audit_log"
                    )
                    audit_rows = cur.fetchall()

            assert len(audit_rows) == 47
            for target_system, payload_json in audit_rows:
                keys = _collect_json_keys(payload_json)
                assert keys.isdisjoint(RESTRICTED_COMMERCIAL_FIELDS), (
                    f"Restricted commercial field leaked to {target_system}: "
                    f"{keys & RESTRICTED_COMMERCIAL_FIELDS}"
                )
                if target_system in ("VNPC", "E_LABEL"):
                    assert keys.isdisjoint(PUBLIC_FORBIDDEN_FIELDS), (
                        f"Public forbidden field leaked to {target_system}: "
                        f"{keys & PUBLIC_FORBIDDEN_FIELDS}"
                    )

            # Negative check: inject commercial + B2B fields onto Public E-Label endpoint
            dirty_public_payload = {
                "product_name": "Thanh long sấy lạnh ruột đỏ gói 250g",
                "product_image_url": "https://cdn.longchau-dragonfruit.vn/products/fg-df-red-250g.jpg",
                "pack_spec": "Gói 250g",
                "net_weight_kg": "0.250",
                "gtin_14": "08936012340013",
                "batch_ai10": "FG20261103R01",
                "uid_digital_link": "https://id.txng.gov.vn/01/08936012340013/10/FG20261103R01",
                "producer_name": "Tổ hợp Chế biến Thanh long Long Châu",
                "producer_address": "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)",
                "producer_gln": "8936012349009",
                "origin_province": "Tỉnh Tây Ninh (Long An cũ)",
                "puc_codes": ["VN-LAOT-0045"],
                "manufacture_date": "2026-11-03",
                "expiry_date": "2027-11-03",
                "applied_standard": "TCCS 01:2026/LC-TL | HACCP & ISO 22000",
                "cert_standard": "GlobalGAP",
                "moisture_pct": "12.40",
                "process_summary": "Sấy lạnh Heat Pump < 15% ẩm",
                "recall_status": "ACTIVE",
                "recall_reason": None,
                "recalled_at": None,
                "unit_price_vnd": 18500,
                "customer_gln": "8936032010019",
            }
            resp = client.post(
                "/api/v1/e-label/publish",
                json=dirty_public_payload,
                headers={"X-Idempotency-Key": "NEG-PRIVACY-TEST::E_LABEL"},
            )
            assert resp.status_code == 422

    def test_tc_int_06_regulator_view_9_fields(self) -> None:
        """TC_INT_06: Regulator View returns full 9-field dossier (Art. 23 Cl. 5) with 0 leaks."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            with db_conn() as conn:
                sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

            resp = client.get(
                "/api/v1/national-txng/batches/FG-DF-MIX-500G%23FG20261104M01/regulator-view"
            )
            assert resp.status_code == 200
            dossier = resp.json()

            assert dossier["batch_uid"] == "FG-DF-MIX-500G#FG20261104M01"
            assert len(dossier["cte_events"]) >= 1
            assert len(dossier["genealogy_edges"]) == 2
            assert dossier["mass_balance_summary"] is not None
            assert Decimal(str(dossier["mass_balance_summary"]["variance_kg"])) == Decimal("0")
            assert len(dossier["handling_units"]) == 1
            assert dossier["handling_units"][0]["sscc_18"] == "089360123400000044"

            exp_date = date.fromisoformat(dossier["expiry_date"])
            ret_date = date.fromisoformat(dossier["retention_until_date"])
            assert ret_date >= _add_12_months(exp_date)

            all_keys = _collect_json_keys(dossier)
            assert all_keys.isdisjoint(RESTRICTED_COMMERCIAL_FIELDS)


# =============================================================================
# GROUP 4: Mock Recall Drill (TCVN 12850:2019 & Decree 37/2026 Art. 52-53)
# =============================================================================


class TestGroup4MockRecallDrill:
    """UC-04 — End-to-End Mock Recall Drill (Split 1->N & Merge N->1)."""

    def test_tc_rec_01_full_mock_recall_drill_split_batch(self) -> None:
        """TC_REC_01: Full Mock Recall starting from FG20261103R01 -> 2 FG batches RECALLED."""
        run_pipeline(mode="clean")

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            _reset_integration_and_mock(client)
            with db_conn() as conn:
                sync_all_targets(conn, base_url=MOCK_BASE_URL, client=client)

                # Step 1: Backward Trace from suspected batch FG-DF-RED-250G#FG20261103R01
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT aufnr, rm_batch_uid, supplier_code, puc_code, cert_std, po_number
                        FROM canonical.v_backward_trace
                        WHERE fg_batch_uid = 'FG-DF-RED-250G#FG20261103R01'
                        """
                    )
                    back_rows = cur.fetchall()

                assert len(back_rows) == 1
                aufnr, rm_uid, sup_code, puc_code, cert_std, po_number = back_rows[0]
                assert aufnr == "10000451"
                assert rm_uid == "RM-DF-RED-FRESH#RM20261101R01"
                assert sup_code == "SUP-LA-001"
                assert puc_code == "VN-LAOT-0045"
                assert cert_std == "GlobalGAP"
                assert po_number == "4500001001"

                # Step 2: Forward Trace from root raw batch RM-DF-RED-FRESH#RM20261101R01
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT fg_batch_uid, fg_batch_ai10, TRIM(fg_gtin_14), dispatch_status,
                               batch_produced_kg, batch_on_hand_sl02_kg, batch_total_shipped_kg,
                               customer_code, vbeln, TRIM(sscc_18)
                        FROM canonical.v_forward_trace_recall
                        WHERE rm_batch_uid = %s
                        ORDER BY fg_batch_ai10
                        """,
                        (rm_uid,),
                    )
                    fwd_rows = cur.fetchall()

                assert len(fwd_rows) == 2
                affected_uids = [r[0] for r in fwd_rows]
                assert affected_uids == [
                    "FG-DF-RED-250G#FG20261103R01",
                    "FG-DF-RED-500G#FG20261103R02",
                ]

                total_produced = sum(r[4] for r in fwd_rows)
                total_on_hand = sum(r[5] for r in fwd_rows)
                total_shipped = sum(r[6] for r in fwd_rows)
                assert total_produced == Decimal("120.000")
                assert total_on_hand == Decimal("70.000")
                assert total_shipped == Decimal("50.000")
                assert total_produced - (total_on_hand + total_shipped) == Decimal("0.000")

                r01_row = fwd_rows[0]
                assert r01_row[7] == "CUS-VN-001"
                assert r01_row[8] == "80000501"
                assert r01_row[9] == "089360123400000013"

                # Step 3: Trigger Recall Alert on BOTH sibling FG batches
                reason = (
                    "Diễn tập thu hồi MRD-2026-001 (TCVN 12850): Nghi vấn vi sinh/độ ẩm "
                    "trên nhánh lô nguyên liệu RM20261101R01 (Lệnh SX 10000451)."
                )
                for b_uid in affected_uids:
                    res = trigger_recall_alert(
                        conn,
                        batch_uid=b_uid,
                        recall_reason=reason,
                        base_url=MOCK_BASE_URL,
                        client=client,
                    )
                    assert res.http_status == 200
                    assert res.sync_outcome == "SUCCESS"
                    assert res.db_recall_status == "RECALLED"

                # Verify PostgreSQL canonical.can_batches & int_audit_log
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT batch_uid, recall_status
                        FROM canonical.can_batches
                        WHERE batch_uid = ANY(%s)
                        ORDER BY batch_uid
                        """,
                        (affected_uids,),
                    )
                    assert cur.fetchall() == [
                        ("FG-DF-RED-250G#FG20261103R01", "RECALLED"),
                        ("FG-DF-RED-500G#FG20261103R02", "RECALLED"),
                    ]

                    cur.execute(
                        """
                        SELECT COUNT(*)
                        FROM integration.int_audit_log
                        WHERE event_id IS NULL
                          AND target_system = 'E_LABEL'
                          AND sync_outcome = 'SUCCESS'
                        """
                    )
                    assert cur.fetchone()[0] == 2

            # Verify Public Consumer E-Label endpoints reflect RECALLED with 0 forbidden fields
            for gtin, batch_ai10 in [
                ("08936012340013", "FG20261103R01"),
                ("08936012340020", "FG20261103R02"),
            ]:
                elabel_resp = client.get(f"/api/v1/e-label/{gtin}/{batch_ai10}")
                assert elabel_resp.status_code == 200
                body = elabel_resp.json()
                assert body["recall_status"] == "RECALLED"
                assert "MRD-2026-001" in (body["recall_reason"] or "")
                assert _collect_json_keys(body).isdisjoint(PUBLIC_FORBIDDEN_FIELDS)

    def test_tc_rec_02_recall_drill_merged_batch_check(self) -> None:
        """TC_REC_02: Verify Backward + Forward recall reconciliation on N->1 merged batch M01."""
        run_pipeline(mode="clean")

        with db_conn() as conn:
            with conn.cursor() as cur:
                # Backward trace: 1 FG -> 2 Raw batches
                cur.execute(
                    """
                    SELECT rm_batch_uid, rm_batch_ai10, puc_code
                    FROM canonical.v_backward_trace
                    WHERE fg_batch_uid = 'FG-DF-MIX-500G#FG20261104M01'
                    ORDER BY rm_batch_ai10
                    """
                )
                back_rows = cur.fetchall()
                assert len(back_rows) == 2
                rm_uids = [r[0] for r in back_rows]
                assert [r[1] for r in back_rows] == ["RM20261103R03", "RM20261103W02"]

                # Forward trace from both raw batches -> deduplicated single FG batch M01
                cur.execute(
                    """
                    SELECT fg_batch_uid,
                           MAX(batch_produced_kg),
                           MAX(batch_on_hand_sl02_kg),
                           MAX(batch_total_shipped_kg),
                           MAX(customer_code),
                           MAX(TRIM(sscc_18))
                    FROM canonical.v_forward_trace_recall
                    WHERE rm_batch_uid = ANY(%s)
                    GROUP BY fg_batch_uid
                    """,
                    (rm_uids,),
                )
                dedup_rows = cur.fetchall()

        assert len(dedup_rows) == 1
        fg_uid, produced, on_hand, shipped, cust_code, sscc = dedup_rows[0]
        assert fg_uid == "FG-DF-MIX-500G#FG20261104M01"
        assert produced == Decimal("70.000")
        assert on_hand == Decimal("10.000")
        assert shipped == Decimal("60.000")
        assert produced - (on_hand + shipped) == Decimal("0.000")
        assert cust_code == "CUS-VN-004"
        assert sscc == "089360123400000044"
