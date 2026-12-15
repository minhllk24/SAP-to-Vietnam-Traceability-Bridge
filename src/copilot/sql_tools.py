"""Strictly Read-Only SQL Tools for the AI Traceability Copilot.

Every database session created in this module is locked at the PostgreSQL driver
& server level with ``conn.set_session(readonly=True, autocommit=True)``. Even
in the event of a logic defect, write/DDL statements are impossible at the DB
engine layer.

All queries target exclusively Clean Core, Governance, and BI Star Schema views
that contain ZERO ``[RESTRICTED]`` commercial pricing columns.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from psycopg2.extensions import connection as PgConnection

from src.db import get_db_connection

# Mapping of the 10 MDG DQ Gate rules to source SAP S/4HANA T-Codes & RACI Owners
SAP_DQ_REMEDIATION_MAP: dict[str, dict[str, str]] = {
    "DQ-01": {
        "sap_tcode": "MM02 (tab Additional Data -> Additional EANs) / LE_HU",
        "raci_owner": "MDG Data Steward",
        "action_vi": "Bổ sung mã GTIN-14 (tiền tố 893) bắt buộc cho mọi SKU thành phẩm FERT (PAC/CS) trong bảng MEAN.",
    },
    "DQ-02": {
        "sap_tcode": "MM02 (tab Additional Data -> Additional EANs) / LE_HU",
        "raci_owner": "MDG Data Steward",
        "action_vi": "Tính lại và sửa chữ số kiểm tra GS1 Mod-10 hợp lệ cho GTIN-14 / GLN-13 / SSCC-18.",
    },
    "DQ-03": {
        "sap_tcode": "MM02 (tab Additional Data -> Additional EANs) / LE_HU",
        "raci_owner": "MDG Data Steward",
        "action_vi": "Xử lý trùng lặp GTIN-14 giữa các cặp (MATNR, MEINH) để đảm bảo định danh duy nhất 1:1.",
    },
    "DQ-04": {
        "sap_tcode": "BP / SPRO (Enterprise Structure & GLN Registry)",
        "raci_owner": "MDG Data Steward",
        "action_vi": "Đăng ký mã GLN-13 hợp lệ cho kho lưu trữ (LGORT) hoặc đối tác (BP) trong danh mục quản trị.",
    },
    "DQ-05": {
        "sap_tcode": "MSC2N (Batch Master) & QA32 (Inspection Lot)",
        "raci_owner": "QA Manager",
        "action_vi": "Chuẩn hóa mã lô CHARG theo GS1 AI (10) (chỉ chứa ký tự chữ/số/gạch ngang, độ dài 1..20).",
    },
    "DQ-06": {
        "sap_tcode": "MSC2N (Batch Master) & QA32 (Inspection Lot)",
        "raci_owner": "QA Manager",
        "action_vi": "Điều chỉnh ngày kiểm định QA (>= ngày nhập kho GR 101) và hạn sử dụng VFDAT > ngày SX HSDAT.",
    },
    "DQ-07": {
        "sap_tcode": "MIGO (Goods Movement) & CO02 (Production Order)",
        "raci_owner": "SAP MM/PP Key User",
        "action_vi": "Hủy/đảo chứng từ có số lượng giao dịch vật tư hoặc trọng lượng Pa-lét <= 0 và hạch toán lại.",
    },
    "DQ-08": {
        "sap_tcode": "MIGO (Goods Movement) & CO02 (Production Order)",
        "raci_owner": "SAP MM/PP Key User",
        "action_vi": "Hạch toán bổ sung phiếu xuất nguyên liệu Mvt 261 cho lệnh sản xuất đã nhập thành phẩm Mvt 101.",
    },
    "DQ-09": {
        "sap_tcode": "QA32 / MSC2N (kiểm định độ ẩm < 15.0% trước Mvt 601)",
        "raci_owner": "QA Manager",
        "action_vi": "Chặn xuất kho Mvt 601 đối với lô chưa đạt QA PASSED hoặc có độ ẩm >= 15.0% (ngưỡng sấy lạnh).",
    },
    "DQ-10": {
        "sap_tcode": "CO02 / CO11N (đối soát 261 = 101 + 551 + Process Loss)",
        "raci_owner": "SAP PP Key User",
        "action_vi": "Đối soát lại định mức sản xuất, phế phẩm Mvt 551 và hao hụt bay hơi ẩm để sai lệch = 0.000 KG.",
    },
}


def _open_readonly_connection() -> PgConnection:
    """Open a PostgreSQL connection strictly locked to READ-ONLY session mode."""
    conn = get_db_connection()
    conn.set_session(readonly=True, autocommit=True)
    return conn


def _to_float(value: Any, decimals: int = 3) -> float:
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        return round(float(value), decimals)
    return round(float(value), decimals)


def _to_iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def tool_dq_triage() -> dict[str, Any]:
    """Tool 1: Grounded Data Quality Gate triage with SAP S/4HANA T-Code remediation."""
    conn = _open_readonly_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    total_staging_records,
                    distinct_critical_records,
                    total_exceptions_open,
                    total_fert_gtin_pairs,
                    valid_fert_gtin_pairs,
                    total_registered_glns,
                    valid_registered_glns,
                    overall_dq_pass_rate_pct,
                    valid_gtin_pct,
                    valid_gln_pct
                FROM bi.kpi_dq_staging_metrics
                """
            )
            kpi_row = cur.fetchone()

            if kpi_row is not None:
                total_staging = int(kpi_row[0])
                distinct_critical = int(kpi_row[1])
                open_exceptions = int(kpi_row[2])
                total_gtin_pairs = int(kpi_row[3])
                valid_gtin_pairs = int(kpi_row[4])
                total_glns = int(kpi_row[5])
                valid_glns = int(kpi_row[6])
                overall_pass_pct = round(float(kpi_row[7] or 0) * 100.0, 2)
                valid_gtin_pct = round(float(kpi_row[8] or 0) * 100.0, 2)
                valid_gln_pct = round(float(kpi_row[9] or 0) * 100.0, 2)
            else:
                total_staging = 0
                distinct_critical = 0
                open_exceptions = 0
                total_gtin_pairs = 0
                valid_gtin_pairs = 0
                total_glns = 0
                valid_glns = 0
                overall_pass_pct = 100.0
                valid_gtin_pct = 100.0
                valid_gln_pct = 100.0

            cur.execute(
                """
                SELECT
                    e.rule_id,
                    COALESCE(r.rule_name_vi, e.rule_id) AS rule_name_vi,
                    COALESCE(r.rule_category, 'General') AS rule_category,
                    e.severity,
                    e.source_table,
                    e.record_key,
                    e.field_name,
                    e.bad_value,
                    e.error_message
                FROM governance.dq_exceptions e
                LEFT JOIN bi.dim_dq_rule r
                  ON r.rule_id = e.rule_id
                WHERE e.resolved_flag = FALSE
                ORDER BY e.rule_id, e.exception_id
                """
            )
            exc_rows = cur.fetchall()
    finally:
        conn.close()

    by_rule_map: dict[str, dict[str, Any]] = {}
    exceptions_detail: list[dict[str, Any]] = []

    for (
        rule_id,
        rule_name_vi,
        rule_category,
        severity,
        source_table,
        record_key,
        field_name,
        bad_value,
        error_message,
    ) in exc_rows:
        remediation = SAP_DQ_REMEDIATION_MAP.get(
            rule_id,
            {
                "sap_tcode": "MDG / SAP S/4HANA Source Fix",
                "raci_owner": "MDG Data Steward",
                "action_vi": "Rà soát và chuẩn hóa dữ liệu tại nguồn SAP S/4HANA trước khi chạy lại Pipeline.",
            },
        )
        exceptions_detail.append(
            {
                "rule_id": rule_id,
                "rule_name_vi": rule_name_vi,
                "rule_category": rule_category,
                "severity": severity,
                "source_table": source_table,
                "record_key": record_key,
                "field_name": field_name,
                "bad_value": bad_value,
                "error_message": error_message,
                "sap_tcode": remediation["sap_tcode"],
                "raci_owner": remediation["raci_owner"],
            }
        )

        entry = by_rule_map.get(rule_id)
        if entry is None:
            entry = {
                "rule_id": rule_id,
                "rule_name_vi": rule_name_vi,
                "rule_category": rule_category,
                "exception_count": 0,
                "sap_tcode": remediation["sap_tcode"],
                "raci_owner": remediation["raci_owner"],
                "action_vi": remediation["action_vi"],
                "source_tables": [],
                "sample_keys": [],
            }
            by_rule_map[rule_id] = entry

        entry["exception_count"] += 1
        if source_table not in entry["source_tables"]:
            entry["source_tables"].append(source_table)
        if len(entry["sample_keys"]) < 3:
            entry["sample_keys"].append(record_key)

    return {
        "total_staging_records": total_staging,
        "distinct_critical_records": distinct_critical,
        "open_exceptions_count": open_exceptions,
        "overall_dq_pass_rate_pct": overall_pass_pct,
        "valid_gtin_pairs": valid_gtin_pairs,
        "total_gtin_pairs": total_gtin_pairs,
        "valid_gtin_pct": valid_gtin_pct,
        "valid_glns": valid_glns,
        "total_glns": total_glns,
        "valid_gln_pct": valid_gln_pct,
        "rules_triggered_count": len(by_rule_map),
        "by_rule": list(by_rule_map.values()),
        "exceptions": exceptions_detail,
    }


def tool_recall_briefing(batch_code: str | None = None) -> dict[str, Any]:
    """Tool 2: Grounded Recall Briefing (RM Forward 1->N, FG Backward N->1, or 2-Stage Overview)."""
    cleaned_code = batch_code.strip().upper() if batch_code and batch_code.strip() else None

    conn = _open_readonly_connection()
    try:
        with conn.cursor() as cur:
            # Determine if batch_code belongs to ROH (RM...) or FERT (FG...)
            resolved_mtart: str | None = None
            resolved_batch_uid: str | None = None
            resolved_batch_ai10: str | None = None

            if cleaned_code is not None:
                cur.execute(
                    """
                    SELECT batch_uid, batch_ai10, mtart
                    FROM canonical.can_batches
                    WHERE UPPER(batch_ai10) = %s OR UPPER(batch_uid) = %s
                    LIMIT 1
                    """,
                    (cleaned_code, cleaned_code),
                )
                match_row = cur.fetchone()
                if match_row is not None:
                    resolved_batch_uid = str(match_row[0])
                    resolved_batch_ai10 = str(match_row[1])
                    resolved_mtart = str(match_row[2])

            # Case A: Raw Material Batch (Forward Recall Trace — Anti-Double-Counting)
            if resolved_mtart == "ROH" and resolved_batch_uid is not None:
                cur.execute(
                    """
                    SELECT
                        rm_batch_uid,
                        rm_matnr,
                        rm_material_name,
                        rm_batch_ai10,
                        rm_puc_code,
                        rm_cert_std,
                        aufnr,
                        allocation_ratio,
                        fg_batch_uid,
                        fg_matnr,
                        fg_product_name,
                        TRIM(fg_gtin_14) AS fg_gtin_14,
                        fg_batch_ai10,
                        fg_hsdat,
                        fg_vfdat,
                        fg_retention_until_date,
                        fg_recall_status,
                        dispatch_status,
                        batch_produced_kg,
                        batch_total_shipped_kg,
                        batch_on_hand_sl02_kg,
                        vbeln,
                        TRIM(sscc_18) AS sscc_18,
                        hu_shipped_kg,
                        customer_code,
                        customer_name,
                        TRIM(customer_gln) AS customer_gln,
                        customer_region
                    FROM canonical.v_forward_trace_recall
                    WHERE rm_batch_uid = %s
                    ORDER BY fg_batch_ai10, vbeln NULLS LAST, sscc_18 NULLS LAST
                    """,
                    (resolved_batch_uid,),
                )
                fwd_rows = cur.fetchall()

                cur.execute(
                    """
                    SELECT DISTINCT
                        supplier_code,
                        supplier_name,
                        TRIM(supplier_gln) AS supplier_gln,
                        po_number,
                        puc_code,
                        cert_std,
                        origin_region
                    FROM canonical.v_backward_trace
                    WHERE rm_batch_uid = %s
                    LIMIT 1
                    """,
                    (resolved_batch_uid,),
                )
                sup_row = cur.fetchone()

                distinct_fg: dict[str, dict[str, Any]] = {}
                customers_map: dict[tuple[str, str, str], dict[str, Any]] = {}
                rm_meta: dict[str, Any] = {
                    "rm_batch_uid": resolved_batch_uid,
                    "rm_batch_ai10": resolved_batch_ai10,
                    "rm_matnr": None,
                    "rm_material_name": None,
                    "puc_code": sup_row[4] if sup_row else None,
                    "cert_std": sup_row[5] if sup_row else None,
                    "supplier_code": sup_row[0] if sup_row else None,
                    "supplier_name": sup_row[1] if sup_row else None,
                    "supplier_gln": sup_row[2] if sup_row else None,
                    "po_number": sup_row[3] if sup_row else None,
                    "origin_region": sup_row[6] if sup_row else None,
                }

                for r in fwd_rows:
                    if rm_meta["rm_matnr"] is None:
                        rm_meta["rm_matnr"] = r[1]
                        rm_meta["rm_material_name"] = r[2]
                        rm_meta["puc_code"] = rm_meta["puc_code"] or r[4]
                        rm_meta["cert_std"] = rm_meta["cert_std"] or r[5]

                    fg_uid = str(r[8])
                    if fg_uid not in distinct_fg:
                        distinct_fg[fg_uid] = {
                            "fg_batch_uid": fg_uid,
                            "fg_matnr": r[9],
                            "fg_product_name": r[10],
                            "fg_gtin_14": r[11],
                            "fg_batch_ai10": r[12],
                            "aufnr": r[6],
                            "allocation_ratio": _to_float(r[7], 6),
                            "hsdat": _to_iso(r[13]),
                            "vfdat": _to_iso(r[14]),
                            "retention_until_date": _to_iso(r[15]),
                            "recall_status": r[16],
                            "dispatch_status": r[17],
                            "produced_kg": _to_float(r[18], 3),
                            "shipped_kg": _to_float(r[19], 3),
                            "on_hand_sl02_kg": _to_float(r[20], 3),
                        }

                    vbeln = r[21]
                    sscc_18 = r[22]
                    customer_code = r[24]
                    if customer_code or sscc_18 or vbeln:
                        ckey = (str(r[12]), str(vbeln or ""), str(sscc_18 or ""))
                        if ckey not in customers_map:
                            customers_map[ckey] = {
                                "fg_batch_ai10": r[12],
                                "customer_code": customer_code,
                                "customer_name": r[25],
                                "customer_gln": r[26],
                                "customer_region": r[27],
                                "vbeln": vbeln,
                                "sscc_18": sscc_18,
                                "hu_shipped_kg": _to_float(r[23], 3),
                            }

                fg_list = list(distinct_fg.values())
                customers_list = list(customers_map.values())
                total_produced = round(sum(f["produced_kg"] for f in fg_list), 3)
                total_on_hand = round(sum(f["on_hand_sl02_kg"] for f in fg_list), 3)
                total_shipped = round(sum(f["shipped_kg"] for f in fg_list), 3)
                mass_balance_pct = (
                    round(((total_on_hand + total_shipped) / total_produced) * 100.0, 2)
                    if total_produced > 0
                    else 100.0
                )

                return {
                    "scope": "raw_batch_forward_recall",
                    "queried_batch_code": cleaned_code,
                    "raw_batch": rm_meta,
                    "affected_fg_batches_count": len(fg_list),
                    "affected_fg_batches": fg_list,
                    "produced_kg": total_produced,
                    "on_hand_sl02_kg": total_on_hand,
                    "shipped_kg": total_shipped,
                    "mass_balance_pct": mass_balance_pct,
                    "affected_customers_count": len(
                        {c["customer_code"] for c in customers_list if c["customer_code"]}
                    ),
                    "affected_customers": customers_list,
                }

            # Case B: Finished Goods Batch (Backward Trace + Stage 2 Dispatch + Split Sibling Alert)
            if resolved_mtart == "FERT" and resolved_batch_uid is not None:
                cur.execute(
                    """
                    SELECT
                        fg_batch_uid,
                        fg_matnr,
                        fg_product_name,
                        TRIM(fg_gtin_14) AS fg_gtin_14,
                        fg_batch_ai10,
                        fg_hsdat,
                        fg_vfdat,
                        fg_moisture_pct,
                        fg_recall_status,
                        aufnr,
                        rm_batch_uid,
                        rm_matnr,
                        rm_material_name,
                        rm_batch_ai10,
                        puc_code,
                        cert_std,
                        rm_qa_status,
                        po_number,
                        supplier_code,
                        supplier_name,
                        TRIM(supplier_gln) AS supplier_gln,
                        origin_region,
                        allocation_ratio,
                        allocated_input_kg,
                        allocated_output_kg
                    FROM canonical.v_backward_trace
                    WHERE fg_batch_uid = %s
                    ORDER BY rm_batch_ai10
                    """,
                    (resolved_batch_uid,),
                )
                bwd_rows = cur.fetchall()

                cur.execute(
                    """
                    SELECT
                        batch_uid,
                        matnr,
                        product_name,
                        TRIM(gtin_14) AS gtin_14,
                        batch_ai10,
                        hsdat,
                        vfdat,
                        retention_until_date,
                        moisture_pct,
                        qa_status,
                        recall_status,
                        produced_101_kg,
                        shipped_601_kg,
                        fg_scrap_kg,
                        on_hand_sl02_kg,
                        variance_kg,
                        is_balanced
                    FROM canonical.v_mass_balance_finished_goods
                    WHERE batch_uid = %s
                    """,
                    (resolved_batch_uid,),
                )
                fg_mb_row = cur.fetchone()

                cur.execute(
                    """
                    SELECT DISTINCT
                        dispatch_status,
                        vbeln,
                        TRIM(sscc_18) AS sscc_18,
                        hu_shipped_kg,
                        customer_code,
                        customer_name,
                        TRIM(customer_gln) AS customer_gln,
                        customer_region
                    FROM canonical.v_forward_trace_recall
                    WHERE fg_batch_uid = %s
                    ORDER BY vbeln NULLS LAST, sscc_18 NULLS LAST
                    """,
                    (resolved_batch_uid,),
                )
                dispatch_rows = cur.fetchall()

                parent_raw_batches: list[dict[str, Any]] = []
                parent_rm_uids: list[str] = []
                for r in bwd_rows:
                    rm_uid = str(r[10])
                    parent_rm_uids.append(rm_uid)
                    parent_raw_batches.append(
                        {
                            "aufnr": r[9],
                            "rm_batch_uid": rm_uid,
                            "rm_matnr": r[11],
                            "rm_material_name": r[12],
                            "rm_batch_ai10": r[13],
                            "puc_code": r[14],
                            "cert_std": r[15],
                            "rm_qa_status": r[16],
                            "po_number": r[17],
                            "supplier_code": r[18],
                            "supplier_name": r[19],
                            "supplier_gln": r[20],
                            "origin_region": r[21],
                            "allocation_ratio": _to_float(r[22], 6),
                            "allocated_input_kg": _to_float(r[23], 3),
                            "allocated_output_kg": _to_float(r[24], 3),
                        }
                    )

                # Identify sibling FG batches sharing any of the same parent raw batches (Split-lot alert)
                sibling_batches: list[dict[str, Any]] = []
                if parent_rm_uids:
                    cur.execute(
                        """
                        SELECT DISTINCT
                            rm_batch_ai10,
                            fg_batch_uid,
                            fg_batch_ai10,
                            fg_product_name,
                            dispatch_status,
                            batch_produced_kg,
                            batch_on_hand_sl02_kg,
                            batch_total_shipped_kg,
                            fg_recall_status
                        FROM canonical.v_forward_trace_recall
                        WHERE rm_batch_uid = ANY(%s)
                          AND fg_batch_uid <> %s
                        ORDER BY fg_batch_ai10
                        """,
                        (parent_rm_uids, resolved_batch_uid),
                    )
                    for s in cur.fetchall():
                        sibling_batches.append(
                            {
                                "shared_rm_batch_ai10": s[0],
                                "fg_batch_uid": s[1],
                                "fg_batch_ai10": s[2],
                                "fg_product_name": s[3],
                                "dispatch_status": s[4],
                                "produced_kg": _to_float(s[5], 3),
                                "on_hand_sl02_kg": _to_float(s[6], 3),
                                "shipped_kg": _to_float(s[7], 3),
                                "recall_status": s[8],
                            }
                        )

                customers_dispatched: list[dict[str, Any]] = []
                dispatch_status_val = "IN_STOCK_SL02"
                for d in dispatch_rows:
                    dispatch_status_val = str(d[0])
                    if d[4] or d[2] or d[1]:
                        customers_dispatched.append(
                            {
                                "vbeln": d[1],
                                "sscc_18": d[2],
                                "hu_shipped_kg": _to_float(d[3], 3),
                                "customer_code": d[4],
                                "customer_name": d[5],
                                "customer_gln": d[6],
                                "customer_region": d[7],
                            }
                        )

                fg_summary: dict[str, Any] = {}
                if fg_mb_row is not None:
                    fg_summary = {
                        "batch_uid": fg_mb_row[0],
                        "matnr": fg_mb_row[1],
                        "product_name": fg_mb_row[2],
                        "gtin_14": fg_mb_row[3],
                        "batch_ai10": fg_mb_row[4],
                        "hsdat": _to_iso(fg_mb_row[5]),
                        "vfdat": _to_iso(fg_mb_row[6]),
                        "retention_until_date": _to_iso(fg_mb_row[7]),
                        "moisture_pct": _to_float(fg_mb_row[8], 2),
                        "qa_status": fg_mb_row[9],
                        "recall_status": fg_mb_row[10],
                        "dispatch_status": dispatch_status_val,
                        "produced_101_kg": _to_float(fg_mb_row[11], 3),
                        "shipped_601_kg": _to_float(fg_mb_row[12], 3),
                        "fg_scrap_kg": _to_float(fg_mb_row[13], 3),
                        "on_hand_sl02_kg": _to_float(fg_mb_row[14], 3),
                        "variance_kg": _to_float(fg_mb_row[15], 3),
                        "is_balanced": bool(fg_mb_row[16]),
                    }

                return {
                    "scope": "fg_batch_backward_trace",
                    "queried_batch_code": cleaned_code,
                    "is_merged_lot_n_to_1": len(parent_raw_batches) > 1,
                    "fg_batch": fg_summary,
                    "parent_raw_batches_count": len(parent_raw_batches),
                    "parent_raw_batches": parent_raw_batches,
                    "customers_dispatched": customers_dispatched,
                    "sibling_fg_batches_count": len(sibling_batches),
                    "sibling_fg_batches": sibling_batches,
                }

            # Case C: Plant-wide 2-Stage Mass Balance Overview + Recalled Batches
            cur.execute(
                """
                SELECT
                    aufnr,
                    input_261_kg,
                    output_101_kg,
                    scrap_551_kg,
                    process_loss_kg,
                    yield_pct,
                    variance_kg,
                    is_balanced
                FROM canonical.v_mass_balance_production
                ORDER BY aufnr
                """
            )
            stage1_rows = cur.fetchall()

            cur.execute(
                """
                SELECT
                    batch_uid,
                    batch_ai10,
                    product_name,
                    TRIM(gtin_14) AS gtin_14,
                    produced_101_kg,
                    shipped_601_kg,
                    fg_scrap_kg,
                    on_hand_sl02_kg,
                    variance_kg,
                    is_balanced,
                    recall_status
                FROM canonical.v_mass_balance_finished_goods
                ORDER BY batch_ai10
                """
            )
            stage2_rows = cur.fetchall()

            cur.execute(
                """
                SELECT batch_uid, batch_ai10, mtart, recall_status, recall_reason
                FROM canonical.can_batches
                WHERE recall_status = 'RECALLED'
                ORDER BY batch_ai10
                """
            )
            recalled_rows = cur.fetchall()
    finally:
        conn.close()

    stage1_orders = [
        {
            "aufnr": r[0],
            "input_261_kg": _to_float(r[1], 3),
            "output_101_kg": _to_float(r[2], 3),
            "scrap_551_kg": _to_float(r[3], 3),
            "process_loss_kg": _to_float(r[4], 3),
            "yield_pct": _to_float(r[5], 2),
            "variance_kg": _to_float(r[6], 3),
            "is_balanced": bool(r[7]),
        }
        for r in stage1_rows
    ]
    stage2_batches = [
        {
            "batch_uid": r[0],
            "batch_ai10": r[1],
            "product_name": r[2],
            "gtin_14": r[3],
            "produced_101_kg": _to_float(r[4], 3),
            "shipped_601_kg": _to_float(r[5], 3),
            "fg_scrap_kg": _to_float(r[6], 3),
            "on_hand_sl02_kg": _to_float(r[7], 3),
            "variance_kg": _to_float(r[8], 3),
            "is_balanced": bool(r[9]),
            "recall_status": r[10],
        }
        for r in stage2_rows
    ]
    recalled_batches = [
        {
            "batch_uid": r[0],
            "batch_ai10": r[1],
            "mtart": r[2],
            "recall_status": r[3],
            "recall_reason": r[4],
        }
        for r in recalled_rows
    ]

    s1_input = round(sum(o["input_261_kg"] for o in stage1_orders), 3)
    s1_output = round(sum(o["output_101_kg"] for o in stage1_orders), 3)
    s1_scrap = round(sum(o["scrap_551_kg"] for o in stage1_orders), 3)
    s1_loss = round(sum(o["process_loss_kg"] for o in stage1_orders), 3)
    s1_max_var = (
        round(max(abs(o["variance_kg"]) for o in stage1_orders), 3) if stage1_orders else 0.0
    )

    s2_produced = round(sum(b["produced_101_kg"] for b in stage2_batches), 3)
    s2_shipped = round(sum(b["shipped_601_kg"] for b in stage2_batches), 3)
    s2_on_hand = round(sum(b["on_hand_sl02_kg"] for b in stage2_batches), 3)
    s2_scrap = round(sum(b["fg_scrap_kg"] for b in stage2_batches), 3)
    s2_max_var = (
        round(max(abs(b["variance_kg"]) for b in stage2_batches), 3) if stage2_batches else 0.0
    )

    return {
        "scope": "mass_balance_overview",
        "queried_batch_code": cleaned_code,
        "batch_not_found": cleaned_code is not None,
        "stage1_production": {
            "orders_count": len(stage1_orders),
            "balanced_orders_count": sum(1 for o in stage1_orders if o["is_balanced"]),
            "total_input_261_kg": s1_input,
            "total_output_101_kg": s1_output,
            "total_scrap_551_kg": s1_scrap,
            "total_process_loss_kg": s1_loss,
            "avg_yield_pct": round((s1_output / s1_input) * 100.0, 2) if s1_input > 0 else 0.0,
            "max_variance_kg": s1_max_var,
            "orders": stage1_orders,
        },
        "stage2_finished_goods": {
            "batches_count": len(stage2_batches),
            "balanced_batches_count": sum(1 for b in stage2_batches if b["is_balanced"]),
            "total_produced_101_kg": s2_produced,
            "total_shipped_601_kg": s2_shipped,
            "total_on_hand_sl02_kg": s2_on_hand,
            "total_fg_scrap_kg": s2_scrap,
            "max_variance_kg": s2_max_var,
            "batches": stage2_batches,
        },
        "recalled_batches_count": len(recalled_batches),
        "recalled_batches": recalled_batches,
    }


def tool_integration_health() -> dict[str, Any]:
    """Tool 3: Grounded Integration Audit (409/503), Retry Queue & Retention Health."""
    conn = _open_readonly_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*)::BIGINT AS total_api_calls,
                    COUNT(DISTINCT idempotency_key)::BIGINT AS unique_keys_total,
                    COUNT(DISTINCT idempotency_key) FILTER (WHERE sync_outcome = 'SUCCESS')::BIGINT
                        AS unique_keys_delivered,
                    COUNT(*) FILTER (WHERE has_uid_link = TRUE)::BIGINT AS uid_links_issued,
                    MAX(retention_until_date) AS max_retention_until_date
                FROM bi.fact_integration_audit
                """
            )
            agg_row = cur.fetchone()

            cur.execute(
                """
                SELECT sync_outcome, COUNT(*)::BIGINT
                FROM bi.fact_integration_audit
                GROUP BY sync_outcome
                """
            )
            outcome_rows = cur.fetchall()

            cur.execute(
                """
                SELECT target_system, sync_outcome, COUNT(*)::BIGINT
                FROM bi.fact_integration_audit
                GROUP BY target_system, sync_outcome
                ORDER BY target_system, sync_outcome
                """
            )
            target_rows = cur.fetchall()

            cur.execute(
                """
                SELECT status, COUNT(*)::BIGINT
                FROM bi.fact_retry_queue
                GROUP BY status
                """
            )
            retry_rows = cur.fetchall()
    finally:
        conn.close()

    total_calls = int(agg_row[0]) if agg_row and agg_row[0] is not None else 0
    unique_total = int(agg_row[1]) if agg_row and agg_row[1] is not None else 0
    unique_delivered = int(agg_row[2]) if agg_row and agg_row[2] is not None else 0
    uid_links_issued = int(agg_row[3]) if agg_row and agg_row[3] is not None else 0
    max_retention = _to_iso(agg_row[4]) if agg_row else None

    by_sync_outcome: dict[str, int] = {
        "SUCCESS": 0,
        "SKIPPED_409": 0,
        "RETRY_503": 0,
        "FAILED": 0,
    }
    for outcome, cnt in outcome_rows:
        by_sync_outcome[str(outcome)] = int(cnt)

    by_target_system: dict[str, dict[str, int]] = {
        "VNPC": {"total": 0, "SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0, "FAILED": 0},
        "NATIONAL_TXNG": {"total": 0, "SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0, "FAILED": 0},
        "E_LABEL": {"total": 0, "SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0, "FAILED": 0},
    }
    for target, outcome, cnt in target_rows:
        t_key = str(target)
        o_key = str(outcome)
        bucket = by_target_system.setdefault(
            t_key,
            {"total": 0, "SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0, "FAILED": 0},
        )
        bucket[o_key] = int(cnt)
        bucket["total"] += int(cnt)

    retry_queue_status: dict[str, int] = {
        "PENDING": 0,
        "SUCCEEDED": 0,
        "DEAD_LETTER": 0,
    }
    for st, cnt in retry_rows:
        retry_queue_status[str(st)] = int(cnt)

    retry_total = sum(retry_queue_status.values())
    final_delivery_rate_pct = (
        round((unique_delivered / unique_total) * 100.0, 2) if unique_total > 0 else 100.0
    )
    retry_recovery_rate_pct = (
        round((retry_queue_status["SUCCEEDED"] / retry_total) * 100.0, 2)
        if retry_total > 0
        else 100.0
    )

    return {
        "total_api_calls": total_calls,
        "by_sync_outcome": by_sync_outcome,
        "by_target_system": by_target_system,
        "unique_keys_total": unique_total,
        "unique_keys_delivered": unique_delivered,
        "final_delivery_rate_pct": final_delivery_rate_pct,
        "uid_links_issued": uid_links_issued,
        "retry_queue_total": retry_total,
        "retry_queue_status": retry_queue_status,
        "retry_recovery_rate_pct": retry_recovery_rate_pct,
        "max_retention_until_date": max_retention,
    }
