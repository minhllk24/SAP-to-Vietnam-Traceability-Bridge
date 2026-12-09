"""Integration Adapter Client & Resilient Retry Worker (Phase 5).

Reads verified Clean Core records from PostgreSQL (governance.xref_*, canonical.*,
canonical.v_*), builds strict Pydantic v2 payloads (extra='forbid'), applies
defense-in-depth privacy sanitization, dispatches to 3 external destination APIs
(VNPC, NATIONAL_TXNG, E_LABEL) with Target-Scoped X-Idempotency-Key headers,
queues HTTP 503 / network failures into integration.int_retry_queue (exponential
backoff + DEAD_LETTER), and writes append-only audit trails into
integration.int_audit_log (>= 12 months post-HSD per Decree 37/2026 Art. 53 Cl. 3).

Usage:
    py -m src.integration.destination_adapter sync --base-url http://127.0.0.1:8000
    py -m src.integration.destination_adapter retry --base-url http://127.0.0.1:8000 --force-now
    py -m src.integration.destination_adapter recall --batch-uid "FG-DF-RED-250G#FG20261103R01" --reason "..."
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Sequence

import httpx
from psycopg2.extras import Json

from src.db import get_db_connection
from src.integration.schemas import (
    CteEventItemPayload,
    GenealogyEdgePayload,
    HandlingUnitPayload,
    MassBalanceSummaryPayload,
    PUBLIC_FORBIDDEN_FIELDS,
    PublicConsumerLabelPayload,
    RESTRICTED_COMMERCIAL_FIELDS,
    RecallAlertPayload,
    RegulatorCteEventPayload,
    TargetSystem,
    VnpcProductPayload,
)

VN_TZ = timezone(timedelta(hours=7))
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
UID_DOMAIN = "https://id.txng.gov.vn"
DEFAULT_MAX_RETRIES = 3

# Enterprise Metadata Constants (Thuan My Complex — aligned with 01_Sample_Payloads_and_Compliance.md)
PRODUCER_NAME = "Tổ hợp Chế biến Thanh long Long Châu"
PRODUCER_ADDRESS = "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)"
PRODUCER_GLN = "8936012349009"
ORIGIN_PROVINCE = "Tỉnh Tây Ninh (Long An cũ)"
APPLIED_STANDARD = "TCCS 01:2026/LC-TL | HACCP & ISO 22000"
PROCESS_SUMMARY = (
    "Sơ chế kho mát SL01 -> Sấy lạnh bơm nhiệt Heat Pump 50-70°C (10-15h) tại SL02 "
    "-> Kiểm định QA độ ẩm <15% -> Đóng túi nhôm hút chân không HACCP"
)
DEFAULT_RECALL_HOTLINE = "1800-893-2026"
DEFAULT_RECALL_GUIDANCE = (
    "Quý khách vui lòng ngừng sử dụng sản phẩm thuộc lô thu hồi và liên hệ điểm bán "
    "hoặc hotline 1800-893-2026 để được thu hồi/đổi trả miễn phí."
)


def _now_vn() -> datetime:
    return datetime.now(tz=VN_TZ)


def _product_image_url(matnr: str) -> str:
    return f"https://cdn.longchau-dragonfruit.vn/products/{matnr.lower()}.jpg"


def _collect_all_keys(obj: Any) -> set[str]:
    """Recursively collect every dictionary key in a JSON-serializable payload."""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_all_keys(item))
    return keys


def _assert_payload_clean(payload_dict: dict[str, Any], target_system: TargetSystem) -> None:
    """Defense-in-Depth privacy guard blocking restricted/B2B fields before HTTP & Audit Log."""
    keys = _collect_all_keys(payload_dict)
    forbidden = (
        PUBLIC_FORBIDDEN_FIELDS
        if target_system in ("VNPC", "E_LABEL")
        else RESTRICTED_COMMERCIAL_FIELDS
    )
    leaked = sorted(keys & forbidden)
    if leaked:
        raise ValueError(
            f"Privacy Sanitizer BLOCKED outbound payload to {target_system}: "
            f"forbidden fields detected: {leaked}"
        )


@dataclass(frozen=True)
class _PreparedMessage:
    target_system: TargetSystem
    endpoint_path: str
    idempotency_key: str
    audit_event_id: str | None
    retry_anchor_event_id: str
    retention_until_date: date
    payload_dict: dict[str, Any]
    batch_uid: str | None = None


@dataclass
class AdapterSyncSummary:
    """Aggregated outcome metrics for sync_all_targets."""

    total_sent: int = 0
    success_count: int = 0
    skipped_409_count: int = 0
    retry_503_count: int = 0
    failed_count: int = 0
    by_target: dict[str, dict[str, int]] = field(default_factory=dict)
    uids_by_batch: dict[str, str] = field(default_factory=dict)


@dataclass
class RetryProcessSummary:
    """Aggregated outcome metrics for process_retry_queue."""

    processed: int = 0
    succeeded: int = 0
    still_pending: int = 0
    dead_lettered: int = 0
    failed_non_retryable: int = 0


@dataclass(frozen=True)
class RecallTriggerResult:
    """Result of end-to-end recall alert execution across PostgreSQL & Public E-Label."""

    batch_uid: str
    gtin_14: str
    batch_ai10: str
    idempotency_key: str
    http_status: int
    sync_outcome: str
    returned_uid_link: str | None
    db_recall_status: str


# =============================================================================
# 1. Payload Builders (Strict Pydantic v2 + Defense-in-Depth Privacy Check)
# =============================================================================


def _build_vnpc_payloads(cur) -> list[_PreparedMessage]:
    """Build 8 VNPC product registration messages (4 FERT SKUs x PAC/CS)."""
    cur.execute(
        """
        SELECT x.matnr,
               x.meinh,
               x.gtin_14,
               m.maktx,
               m.ntgew,
               u.umrez,
               u.umren,
               (
                   SELECT STRING_AGG(DISTINCT b.cert_std, '/' ORDER BY b.cert_std)
                   FROM canonical.can_batches b
                   WHERE b.matnr = x.matnr AND b.cert_std IS NOT NULL
               ) AS cert_standard,
               (
                   SELECT MAX(b.retention_until_date)
                   FROM canonical.can_batches b
                   WHERE b.matnr = x.matnr
               ) AS max_retention_date,
               (
                   SELECT e.event_id
                   FROM canonical.can_cte_events e
                   JOIN canonical.can_cte_event_items i ON i.event_id = e.event_id
                   JOIN canonical.can_batches b ON b.batch_uid = i.batch_uid
                   WHERE b.matnr = x.matnr
                     AND e.cte_type IN ('TRANSFORMATION', 'QA_OBSERVATION')
                   ORDER BY e.event_ts ASC, e.event_id ASC
                   LIMIT 1
               ) AS anchor_event_id
        FROM governance.xref_material_gtin x
        JOIN staging.stg_mara m ON m.matnr = x.matnr
        JOIN staging.stg_marm u ON u.matnr = x.matnr AND u.meinh = x.meinh
        ORDER BY x.matnr, x.meinh
        """
    )

    messages: list[_PreparedMessage] = []
    for (
        matnr,
        meinh,
        gtin_14,
        maktx,
        ntgew,
        umrez,
        umren,
        cert_std,
        max_ret,
        anchor_eid,
    ) in cur.fetchall():
        base_g = int(Decimal(str(ntgew)) * Decimal("1000"))
        ratio = Decimal(str(umrez)) / Decimal(str(umren))
        net_kg = (ratio * Decimal(str(ntgew))).quantize(Decimal("0.001"))

        if meinh == "CS":
            pack_spec = f"Thùng {int(ratio)} gói x {base_g}g (CS)"
            product_name = f"{maktx} - Thùng {int(ratio)} gói"
        else:
            pack_spec = f"Gói {base_g}g (PAC)"
            product_name = maktx

        model = VnpcProductPayload(
            gtin_14=gtin_14.strip(),
            product_name=product_name,
            product_image_url=_product_image_url(matnr),
            pack_spec=pack_spec,
            net_weight_kg=net_kg,
            producer_name=PRODUCER_NAME,
            producer_address=PRODUCER_ADDRESS,
            producer_gln=PRODUCER_GLN,
            origin_province=ORIGIN_PROVINCE,
            applied_standard=APPLIED_STANDARD,
            cert_standard=cert_std or "GlobalGAP/VietGAP",
        )
        payload_dict = model.model_dump(mode="json")
        _assert_payload_clean(payload_dict, "VNPC")

        messages.append(
            _PreparedMessage(
                target_system="VNPC",
                endpoint_path="/api/v1/vnpc/products",
                idempotency_key=f"VNPC-PRODUCT-{gtin_14.strip()}::VNPC",
                audit_event_id=anchor_eid,
                retry_anchor_event_id=anchor_eid,
                retention_until_date=max_ret,
                payload_dict=payload_dict,
            )
        )
    return messages


def _build_national_txng_payloads(cur) -> list[_PreparedMessage]:
    """Build 33 National TXNG CTE messages ordered chronologically (event_ts, event_id)."""
    # Preload batch metadata (with display product name)
    cur.execute(
        """
        SELECT b.batch_uid, b.matnr, b.mtart, m.maktx, b.hsdat, b.vfdat, b.cert_std
        FROM canonical.can_batches b
        LEFT JOIN staging.stg_mara m ON m.matnr = b.matnr
        """
    )
    batch_meta = {
        uid: {
            "matnr": matnr,
            "mtart": mtart,
            "maktx": maktx,
            "hsdat": hsdat,
            "vfdat": vfdat,
            "cert_std": cert_std,
        }
        for uid, matnr, mtart, maktx, hsdat, vfdat, cert_std in cur.fetchall()
    }

    # Preload production Mass Balance summaries by AUFNR
    cur.execute(
        """
        SELECT aufnr, input_261_kg, output_101_kg, scrap_551_kg,
               process_loss_kg, variance_kg, is_balanced
        FROM canonical.v_mass_balance_production
        """
    )
    mb_by_aufnr = {
        aufnr: MassBalanceSummaryPayload(
            input_261_kg=Decimal(str(inp)),
            output_101_kg=Decimal(str(out)),
            scrap_551_kg=Decimal(str(scr)),
            process_loss_kg=Decimal(str(loss)),
            variance_kg=Decimal(str(var)),
            is_balanced=bool(bal),
        )
        for aufnr, inp, out, scr, loss, var, bal in cur.fetchall()
    }

    # Preload genealogy edges by event_id
    cur.execute(
        """
        SELECT event_id, parent_batch_uid, child_batch_uid, aufnr,
               allocation_ratio, allocated_input_kg, allocated_output_kg,
               allocated_scrap_kg, allocated_process_loss_kg
        FROM canonical.can_batch_genealogy
        ORDER BY edge_id
        """
    )
    edges_by_event: dict[str, list[GenealogyEdgePayload]] = {}
    for eid, p_uid, c_uid, aufnr, ratio, a_in, a_out, a_scr, a_loss in cur.fetchall():
        edges_by_event.setdefault(eid, []).append(
            GenealogyEdgePayload(
                parent_batch_uid=p_uid,
                child_batch_uid=c_uid,
                aufnr=aufnr,
                allocation_ratio=Decimal(str(ratio)),
                allocated_input_kg=Decimal(str(a_in)),
                allocated_output_kg=Decimal(str(a_out)),
                allocated_scrap_kg=Decimal(str(a_scr)),
                allocated_process_loss_kg=Decimal(str(a_loss)),
            )
        )

    # Preload handling units indexed by sscc_18 and by vbeln
    cur.execute(
        """
        SELECT sscc_18, carton_gtin_14, batch_uid, vbeln,
               customer_gln, carton_qty, net_weight_kg
        FROM canonical.can_handling_units
        ORDER BY hu_item_id
        """
    )
    hus_by_sscc: dict[str, list[HandlingUnitPayload]] = {}
    hus_by_vbeln: dict[str, list[HandlingUnitPayload]] = {}
    for sscc, c_gtin, b_uid, vbeln, cust_gln, c_qty, net_kg in cur.fetchall():
        hu_obj = HandlingUnitPayload(
            sscc_18=sscc.strip(),
            carton_gtin_14=c_gtin.strip(),
            batch_uid=b_uid,
            vbeln=vbeln,
            customer_gln=cust_gln.strip(),
            carton_qty=Decimal(str(c_qty)),
            net_weight_kg=Decimal(str(net_kg)),
        )
        hus_by_sscc.setdefault(sscc.strip(), []).append(hu_obj)
        hus_by_vbeln.setdefault(vbeln, []).append(hu_obj)

    # Preload event items grouped by event_id
    cur.execute(
        """
        SELECT event_id, item_role, batch_uid, gtin_14, sscc_18,
               qty_entry, uom_entry, qty_kg
        FROM canonical.can_cte_event_items
        ORDER BY item_id
        """
    )
    items_by_event: dict[str, list[CteEventItemPayload]] = {}
    for eid, role, b_uid, gtin14, sscc18, q_entry, uom, q_kg in cur.fetchall():
        items_by_event.setdefault(eid, []).append(
            CteEventItemPayload(
                item_role=role,
                batch_uid=b_uid,
                gtin_14=gtin14.strip() if gtin14 else None,
                sscc_18=sscc18.strip() if sscc18 else None,
                qty_entry=Decimal(str(q_entry)),
                uom_entry=uom,
                qty_kg=Decimal(str(q_kg)),
            )
        )

    # Read all CTE events in strict chronological order
    cur.execute(
        """
        SELECT event_id, idempotency_key, cte_type, event_ts,
               location_gln, partner_gln, sap_doc_type, sap_doc_ref,
               sap_bwart, retention_until_date
        FROM canonical.can_cte_events
        ORDER BY event_ts ASC, event_id ASC
        """
    )

    messages: list[_PreparedMessage] = []
    for (
        eid,
        base_idem_key,
        cte_type,
        event_ts,
        loc_gln,
        partner_gln,
        sap_doc_type,
        sap_doc_ref,
        sap_bwart,
        ret_date,
    ) in cur.fetchall():
        event_items = items_by_event.get(eid, [])
        if not event_items:
            continue

        # Select primary batch for header metadata (prefer OUTPUT/SHIPPED/MOVED with max vfdat)
        role_rank = {"OUTPUT": 0, "SHIPPED": 1, "MOVED": 2, "INPUT": 3, "SCRAP": 4}
        candidate_items = [it for it in event_items if it.batch_uid and it.batch_uid in batch_meta]
        candidate_items.sort(
            key=lambda it: (
                role_rank.get(it.item_role, 99),
                -batch_meta[it.batch_uid]["vfdat"].toordinal(),  # type: ignore[index]
            )
        )
        primary_uid = candidate_items[0].batch_uid if candidate_items else None
        primary_meta = batch_meta[primary_uid] if primary_uid else None

        product_name = primary_meta["maktx"] if primary_meta else None
        product_image_url = (
            _product_image_url(primary_meta["matnr"])
            if (primary_meta and primary_meta["mtart"] == "FERT")
            else None
        )
        mfg_date = primary_meta["hsdat"] if primary_meta else None
        exp_date = primary_meta["vfdat"] if primary_meta else None

        genealogy_edges = edges_by_event.get(eid, []) if cte_type == "TRANSFORMATION" else []
        mass_balance = mb_by_aufnr.get(sap_doc_ref) if cte_type == "TRANSFORMATION" else None

        handling_units: list[HandlingUnitPayload] = []
        if cte_type == "PACKING_TRANSFER" and sap_doc_type == "HU_PACK":
            handling_units = hus_by_sscc.get(sap_doc_ref.strip(), [])
        elif cte_type == "SHIPPING":
            handling_units = hus_by_vbeln.get(sap_doc_ref, [])

        model = RegulatorCteEventPayload(
            event_id=eid,
            cte_type=cte_type,
            event_ts=event_ts,
            location_gln=loc_gln.strip(),
            partner_gln=partner_gln.strip() if partner_gln else None,
            sap_doc_type=sap_doc_type,
            sap_doc_ref=sap_doc_ref,
            sap_bwart=sap_bwart,
            product_name=product_name,
            product_image_url=product_image_url,
            producer_name=PRODUCER_NAME,
            producer_address=PRODUCER_ADDRESS,
            origin_province=ORIGIN_PROVINCE,
            applied_standard=APPLIED_STANDARD,
            manufacture_date=mfg_date,
            expiry_date=exp_date,
            retention_until_date=ret_date,
            items=event_items,
            genealogy_edges=genealogy_edges,
            mass_balance_summary=mass_balance,
            handling_units=handling_units,
        )
        payload_dict = model.model_dump(mode="json")
        _assert_payload_clean(payload_dict, "NATIONAL_TXNG")

        messages.append(
            _PreparedMessage(
                target_system="NATIONAL_TXNG",
                endpoint_path="/api/v1/national-txng/cte-events",
                idempotency_key=f"{base_idem_key}::NATIONAL_TXNG",
                audit_event_id=eid,
                retry_anchor_event_id=eid,
                retention_until_date=ret_date,
                payload_dict=payload_dict,
                batch_uid=primary_uid,
            )
        )
    return messages


def _build_elabel_payloads(cur, uid_by_batch: dict[str, str]) -> list[_PreparedMessage]:
    """Build 6 Public Consumer E-Label payloads (7 fields Art. 23 Cl. 7) for FERT batches."""
    cur.execute(
        """
        SELECT b.batch_uid,
               b.matnr,
               m.maktx,
               m.ntgew,
               b.gtin_14,
               b.batch_ai10,
               b.hsdat,
               b.vfdat,
               b.retention_until_date,
               b.puc_code,
               b.cert_std,
               b.moisture_pct,
               b.recall_status,
               b.recall_reason
        FROM canonical.can_batches b
        JOIN staging.stg_mara m ON m.matnr = b.matnr
        WHERE b.mtart = 'FERT'
        ORDER BY b.batch_ai10
        """
    )
    batches = cur.fetchall()

    messages: list[_PreparedMessage] = []
    for (
        batch_uid,
        matnr,
        maktx,
        ntgew,
        gtin_14,
        batch_ai10,
        hsdat,
        vfdat,
        ret_date,
        fallback_puc,
        cert_std,
        moisture_pct,
        recall_status,
        recall_reason,
    ) in batches:
        # Derive unique sorted PUC codes from recursive backward trace (handles N->1 merged batches)
        cur.execute(
            """
            SELECT DISTINCT puc_code
            FROM canonical.v_backward_trace
            WHERE fg_batch_uid = %s AND puc_code IS NOT NULL
            ORDER BY puc_code
            """,
            (batch_uid,),
        )
        puc_codes = [row[0] for row in cur.fetchall()]
        if not puc_codes and fallback_puc:
            puc_codes = sorted({p.strip() for p in fallback_puc.split(";") if p.strip()})

        clean_gtin = gtin_14.strip()
        expected_uid = f"{UID_DOMAIN}/01/{clean_gtin}/10/{batch_ai10}"
        candidate_uid = uid_by_batch.get(batch_uid)
        uid_link = (
            candidate_uid
            if (candidate_uid and f"/01/{clean_gtin}/" in candidate_uid)
            else expected_uid
        )
        base_g = int(Decimal(str(ntgew)) * Decimal("1000"))

        model = PublicConsumerLabelPayload(
            gtin_14=clean_gtin,
            batch_ai10=batch_ai10,
            uid_digital_link=uid_link,
            product_name=maktx,
            product_image_url=_product_image_url(matnr),
            pack_spec=f"Gói {base_g}g (PAC)",
            net_weight_kg=Decimal(str(ntgew)),
            producer_name=PRODUCER_NAME,
            producer_address=PRODUCER_ADDRESS,
            producer_gln=PRODUCER_GLN,
            origin_province=ORIGIN_PROVINCE,
            puc_codes=puc_codes,
            manufacture_date=hsdat,
            expiry_date=vfdat,
            retention_until_date=ret_date,
            applied_standard=APPLIED_STANDARD,
            cert_standard=cert_std or "GlobalGAP/VietGAP",
            moisture_pct=Decimal(str(moisture_pct)),
            process_summary=PROCESS_SUMMARY,
            recall_status=recall_status,
            recall_reason=recall_reason,
            recalled_at=None,
        )
        payload_dict = model.model_dump(mode="json")
        _assert_payload_clean(payload_dict, "E_LABEL")

        qa_event_id = f"CTE-QA_OBSERVATION-{matnr}-{batch_ai10}"
        messages.append(
            _PreparedMessage(
                target_system="E_LABEL",
                endpoint_path="/api/v1/e-label/publish",
                idempotency_key=f"ELABEL-PUBLISH-{clean_gtin}-{batch_ai10}::E_LABEL",
                audit_event_id=qa_event_id,
                retry_anchor_event_id=qa_event_id,
                retention_until_date=ret_date,
                payload_dict=payload_dict,
                batch_uid=batch_uid,
            )
        )
    return messages


# =============================================================================
# 2. Audit Log Writer, Retry Queue Enqueue & Single-Message Dispatcher
# =============================================================================


def _write_audit_log(
    cur,
    *,
    event_id: str | None,
    target_system: TargetSystem,
    idempotency_key: str,
    http_status: int,
    sync_outcome: str,
    returned_uid_link: str | None,
    payload_dict: dict[str, Any],
    retention_until_date: date,
) -> None:
    """Append an immutable compliance audit entry into integration.int_audit_log."""
    _assert_payload_clean(payload_dict, target_system)
    cur.execute(
        """
        INSERT INTO integration.int_audit_log (
            event_id, target_system, idempotency_key, http_status,
            sync_outcome, returned_uid_link, request_payload_sanitized,
            retention_until_date
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            event_id,
            target_system,
            idempotency_key,
            http_status,
            sync_outcome,
            returned_uid_link,
            Json(payload_dict),
            retention_until_date,
        ),
    )


def _enqueue_retry_if_absent(
    cur,
    *,
    event_id: str,
    target_system: TargetSystem,
    idempotency_key: str,
    payload_dict: dict[str, Any],
    last_error: str,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> None:
    """Queue a retryable 503/network failure into integration.int_retry_queue (deduplicated)."""
    cur.execute(
        """
        SELECT retry_id
        FROM integration.int_retry_queue
        WHERE idempotency_key = %s
          AND target_system = %s
          AND status = 'PENDING'
        LIMIT 1
        """,
        (idempotency_key, target_system),
    )
    if cur.fetchone() is not None:
        return

    next_retry_at = _now_vn() + timedelta(seconds=2)
    cur.execute(
        """
        INSERT INTO integration.int_retry_queue (
            event_id, target_system, idempotency_key, payload_json,
            retry_count, max_retries, next_retry_at, status, last_error
        )
        VALUES (%s, %s, %s, %s, 0, %s, %s, 'PENDING', %s)
        """,
        (
            event_id,
            target_system,
            idempotency_key,
            Json(payload_dict),
            max_retries,
            next_retry_at,
            last_error,
        ),
    )


def _dispatch_single(
    conn,
    client: httpx.Client,
    base_url: str,
    msg: _PreparedMessage,
) -> tuple[int, str, str | None]:
    """Send one sanitized message to destination API and persist Audit / Retry records."""
    _assert_payload_clean(msg.payload_dict, msg.target_system)
    url = f"{base_url.rstrip('/')}{msg.endpoint_path}"
    headers = {"X-Idempotency-Key": msg.idempotency_key}

    http_status = 503
    returned_uid: str | None = None
    last_error: str | None = None

    try:
        resp = client.post(url, json=msg.payload_dict, headers=headers, timeout=10.0)
        http_status = resp.status_code
        if http_status in (200, 201):
            sync_outcome = "SUCCESS"
            try:
                body = resp.json()
                returned_uid = body.get("uid_digital_link")
            except Exception:
                returned_uid = None
        elif http_status == 409:
            sync_outcome = "SKIPPED_409"
        elif http_status == 503:
            sync_outcome = "RETRY_503"
            last_error = f"HTTP 503: {resp.text[:300]}"
        else:
            sync_outcome = "FAILED"
            last_error = f"HTTP {http_status}: {resp.text[:300]}"
    except httpx.RequestError as exc:
        http_status = 503
        sync_outcome = "RETRY_503"
        last_error = f"NetworkError: {exc}"

    with conn:
        with conn.cursor() as cur:
            _write_audit_log(
                cur,
                event_id=msg.audit_event_id,
                target_system=msg.target_system,
                idempotency_key=msg.idempotency_key,
                http_status=http_status,
                sync_outcome=sync_outcome,
                returned_uid_link=returned_uid,
                payload_dict=msg.payload_dict,
                retention_until_date=msg.retention_until_date,
            )
            if sync_outcome == "RETRY_503":
                _enqueue_retry_if_absent(
                    cur,
                    event_id=msg.retry_anchor_event_id,
                    target_system=msg.target_system,
                    idempotency_key=msg.idempotency_key,
                    payload_dict=msg.payload_dict,
                    last_error=last_error or "HTTP 503 Service Unavailable",
                )

    return http_status, sync_outcome, returned_uid


# =============================================================================
# 3. Main Orchestration: sync_all_targets, process_retry_queue & trigger_recall_alert
# =============================================================================


def sync_all_targets(
    conn,
    *,
    base_url: str = DEFAULT_BASE_URL,
    client: httpx.Client | None = None,
    targets: Sequence[TargetSystem] = ("VNPC", "NATIONAL_TXNG", "E_LABEL"),
) -> AdapterSyncSummary:
    """Synchronize Clean Core data from PostgreSQL to VNPC, NATIONAL_TXNG, and E_LABEL."""
    owns_client = client is None
    http_client = client if client is not None else httpx.Client(base_url=base_url, timeout=10.0)
    summary = AdapterSyncSummary()

    def _record(target: str, outcome: str) -> None:
        summary.total_sent += 1
        bucket = summary.by_target.setdefault(
            target, {"SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0, "FAILED": 0}
        )
        bucket[outcome] = bucket.get(outcome, 0) + 1
        if outcome == "SUCCESS":
            summary.success_count += 1
        elif outcome == "SKIPPED_409":
            summary.skipped_409_count += 1
        elif outcome == "RETRY_503":
            summary.retry_503_count += 1
        else:
            summary.failed_count += 1

    try:
        if "VNPC" in targets:
            with conn.cursor() as cur:
                vnpc_msgs = _build_vnpc_payloads(cur)
            for msg in vnpc_msgs:
                _, outcome, _ = _dispatch_single(conn, http_client, base_url, msg)
                _record("VNPC", outcome)

        if "NATIONAL_TXNG" in targets:
            with conn.cursor() as cur:
                txng_msgs = _build_national_txng_payloads(cur)
            for msg in txng_msgs:
                _, outcome, uid_link = _dispatch_single(conn, http_client, base_url, msg)
                if uid_link and msg.batch_uid and "/01/" in uid_link:
                    summary.uids_by_batch.setdefault(msg.batch_uid, uid_link)
                _record("NATIONAL_TXNG", outcome)

        if "E_LABEL" in targets:
            with conn.cursor() as cur:
                elabel_msgs = _build_elabel_payloads(cur, summary.uids_by_batch)
            for msg in elabel_msgs:
                _, outcome, _ = _dispatch_single(conn, http_client, base_url, msg)
                _record("E_LABEL", outcome)
    finally:
        if owns_client:
            http_client.close()

    return summary


def _resolve_retry_endpoint(target_system: TargetSystem, payload_json: dict[str, Any]) -> str:
    if target_system == "VNPC":
        return "/api/v1/vnpc/products"
    if target_system == "NATIONAL_TXNG":
        return "/api/v1/national-txng/cte-events"
    if "contact_hotline" in payload_json:
        return "/api/v1/e-label/recall-alert"
    return "/api/v1/e-label/publish"


def process_retry_queue(
    conn,
    *,
    base_url: str = DEFAULT_BASE_URL,
    client: httpx.Client | None = None,
    force_now: bool = False,
) -> RetryProcessSummary:
    """Replay PENDING items in integration.int_retry_queue with exponential backoff & DLQ."""
    owns_client = client is None
    http_client = client if client is not None else httpx.Client(base_url=base_url, timeout=10.0)
    result = RetryProcessSummary()

    try:
        with conn.cursor() as cur:
            if force_now:
                cur.execute(
                    """
                    SELECT r.retry_id, r.event_id, r.target_system, r.idempotency_key,
                           r.payload_json, r.retry_count, r.max_retries,
                           e.retention_until_date
                    FROM integration.int_retry_queue r
                    JOIN canonical.can_cte_events e ON e.event_id = r.event_id
                    WHERE r.status = 'PENDING'
                    ORDER BY r.retry_id ASC
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT r.retry_id, r.event_id, r.target_system, r.idempotency_key,
                           r.payload_json, r.retry_count, r.max_retries,
                           e.retention_until_date
                    FROM integration.int_retry_queue r
                    JOIN canonical.can_cte_events e ON e.event_id = r.event_id
                    WHERE r.status = 'PENDING'
                      AND r.next_retry_at <= now()
                    ORDER BY r.retry_id ASC
                    """
                )
            pending_rows = cur.fetchall()

        for (
            retry_id,
            event_id,
            target_system,
            idempotency_key,
            payload_json,
            retry_count,
            max_retries,
            fallback_ret_date,
        ) in pending_rows:
            result.processed += 1
            payload_dict: dict[str, Any] = dict(payload_json)
            _assert_payload_clean(payload_dict, target_system)

            endpoint_path = _resolve_retry_endpoint(target_system, payload_dict)
            url = f"{base_url.rstrip('/')}{endpoint_path}"
            headers = {"X-Idempotency-Key": idempotency_key}
            is_recall_alert = target_system == "E_LABEL" and "contact_hotline" in payload_dict
            audit_event_id = None if is_recall_alert else event_id

            ret_str = payload_dict.get("retention_until_date")
            retention_date = date.fromisoformat(ret_str) if isinstance(ret_str, str) else fallback_ret_date

            http_status = 503
            returned_uid: str | None = None
            err_text: str | None = None

            try:
                resp = http_client.post(url, json=payload_dict, headers=headers, timeout=10.0)
                http_status = resp.status_code
                if http_status in (200, 201):
                    try:
                        returned_uid = resp.json().get("uid_digital_link")
                    except Exception:
                        returned_uid = None
                elif http_status != 409:
                    err_text = f"HTTP {http_status}: {resp.text[:300]}"
            except httpx.RequestError as exc:
                http_status = 503
                err_text = f"NetworkError: {exc}"

            new_count = int(retry_count) + 1

            with conn:
                with conn.cursor() as cur:
                    if http_status in (200, 201, 409):
                        sync_outcome = "SUCCESS" if http_status in (200, 201) else "SKIPPED_409"
                        cur.execute(
                            """
                            UPDATE integration.int_retry_queue
                            SET status = 'SUCCEEDED',
                                retry_count = %s,
                                last_error = NULL
                            WHERE retry_id = %s
                            """,
                            (new_count, retry_id),
                        )
                        _write_audit_log(
                            cur,
                            event_id=audit_event_id,
                            target_system=target_system,
                            idempotency_key=idempotency_key,
                            http_status=http_status,
                            sync_outcome=sync_outcome,
                            returned_uid_link=returned_uid,
                            payload_dict=payload_dict,
                            retention_until_date=retention_date,
                        )
                        result.succeeded += 1
                    elif http_status == 503:
                        if new_count >= int(max_retries):
                            cur.execute(
                                """
                                UPDATE integration.int_retry_queue
                                SET status = 'DEAD_LETTER',
                                    retry_count = %s,
                                    last_error = %s
                                WHERE retry_id = %s
                                """,
                                (new_count, err_text or "Max retries exceeded (HTTP 503)", retry_id),
                            )
                            _write_audit_log(
                                cur,
                                event_id=audit_event_id,
                                target_system=target_system,
                                idempotency_key=idempotency_key,
                                http_status=503,
                                sync_outcome="FAILED",
                                returned_uid_link=None,
                                payload_dict=payload_dict,
                                retention_until_date=retention_date,
                            )
                            result.dead_lettered += 1
                        else:
                            delay_seconds = 2 ** new_count  # 2s -> 4s -> 8s exponential backoff
                            next_at = _now_vn() + timedelta(seconds=delay_seconds)
                            cur.execute(
                                """
                                UPDATE integration.int_retry_queue
                                SET status = 'PENDING',
                                    retry_count = %s,
                                    next_retry_at = %s,
                                    last_error = %s
                                WHERE retry_id = %s
                                """,
                                (new_count, next_at, err_text or "HTTP 503 Service Unavailable", retry_id),
                            )
                            _write_audit_log(
                                cur,
                                event_id=audit_event_id,
                                target_system=target_system,
                                idempotency_key=idempotency_key,
                                http_status=503,
                                sync_outcome="RETRY_503",
                                returned_uid_link=None,
                                payload_dict=payload_dict,
                                retention_until_date=retention_date,
                            )
                            result.still_pending += 1
                    else:
                        # Non-retryable 4xx error -> move directly to DEAD_LETTER
                        cur.execute(
                            """
                            UPDATE integration.int_retry_queue
                            SET status = 'DEAD_LETTER',
                                retry_count = %s,
                                last_error = %s
                            WHERE retry_id = %s
                            """,
                            (new_count, err_text or f"Non-retryable HTTP {http_status}", retry_id),
                        )
                        _write_audit_log(
                            cur,
                            event_id=audit_event_id,
                            target_system=target_system,
                            idempotency_key=idempotency_key,
                            http_status=http_status,
                            sync_outcome="FAILED",
                            returned_uid_link=None,
                            payload_dict=payload_dict,
                            retention_until_date=retention_date,
                        )
                        result.failed_non_retryable += 1
    finally:
        if owns_client:
            http_client.close()

    return result


def trigger_recall_alert(
    conn,
    *,
    batch_uid: str,
    recall_reason: str,
    contact_hotline: str = DEFAULT_RECALL_HOTLINE,
    action_guidance: str = DEFAULT_RECALL_GUIDANCE,
    base_url: str = DEFAULT_BASE_URL,
    client: httpx.Client | None = None,
) -> RecallTriggerResult:
    """Flag FERT batch as RECALLED in PostgreSQL and publish Decree 37 Art. 52 Cl. 7 alert."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT matnr, gtin_14, batch_ai10, mtart, retention_until_date
            FROM canonical.can_batches
            WHERE batch_uid = %s
            """,
            (batch_uid,),
        )
        row = cur.fetchone()
    if row is None:
        raise ValueError(f"Batch not found in canonical.can_batches: {batch_uid!r}")

    matnr, gtin_14, batch_ai10, mtart, ret_date = row
    if mtart != "FERT" or not gtin_14:
        raise ValueError(
            f"Recall Alert on Public E-Label requires a FERT batch with GTIN-14, got: {batch_uid!r}"
        )

    clean_gtin = gtin_14.strip()
    now_ts = _now_vn()

    # Step 1: Update canonical.can_batches recall status in PostgreSQL
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE canonical.can_batches
                SET recall_status = 'RECALLED',
                    recall_reason = %s
                WHERE batch_uid = %s
                """,
                (recall_reason, batch_uid),
            )

    # Step 2: Validate & publish public recall alert via E-Label endpoint
    alert_model = RecallAlertPayload(
        gtin_14=clean_gtin,
        batch_ai10=batch_ai10,
        recall_reason=recall_reason,
        recalled_at=now_ts,
        contact_hotline=contact_hotline,
        action_guidance=action_guidance,
    )
    payload_dict = alert_model.model_dump(mode="json")
    _assert_payload_clean(payload_dict, "E_LABEL")

    scoped_key = f"RECALL-ALERT-{clean_gtin}-{batch_ai10}::E_LABEL"
    qa_anchor_event_id = f"CTE-QA_OBSERVATION-{matnr}-{batch_ai10}"
    msg = _PreparedMessage(
        target_system="E_LABEL",
        endpoint_path="/api/v1/e-label/recall-alert",
        idempotency_key=scoped_key,
        audit_event_id=None,  # Intentionally NULL per DDL for standalone Recall Alert calls
        retry_anchor_event_id=qa_anchor_event_id,
        retention_until_date=ret_date,
        payload_dict=payload_dict,
        batch_uid=batch_uid,
    )

    owns_client = client is None
    http_client = client if client is not None else httpx.Client(base_url=base_url, timeout=10.0)
    try:
        http_status, sync_outcome, returned_uid = _dispatch_single(conn, http_client, base_url, msg)
    finally:
        if owns_client:
            http_client.close()

    return RecallTriggerResult(
        batch_uid=batch_uid,
        gtin_14=clean_gtin,
        batch_ai10=batch_ai10,
        idempotency_key=scoped_key,
        http_status=http_status,
        sync_outcome=sync_outcome,
        returned_uid_link=returned_uid,
        db_recall_status="RECALLED",
    )


# =============================================================================
# 4. CLI Entrypoint (sync | retry | recall)
# =============================================================================


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SAP-to-Vietnam Traceability Bridge — Integration Adapter Client."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="Sync Clean Core data to VNPC, NATIONAL_TXNG, and E_LABEL.")
    p_sync.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p_sync.add_argument(
        "--targets",
        nargs="+",
        choices=("VNPC", "NATIONAL_TXNG", "E_LABEL"),
        default=["VNPC", "NATIONAL_TXNG", "E_LABEL"],
    )

    p_retry = sub.add_parser("retry", help="Replay PENDING items in integration.int_retry_queue.")
    p_retry.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p_retry.add_argument(
        "--force-now",
        action="store_true",
        help="Process all PENDING retry items immediately ignoring next_retry_at backoff timer.",
    )

    p_recall = sub.add_parser("recall", help="Trigger Decree 37 Art. 52 Cl. 7 public recall alert.")
    p_recall.add_argument("--batch-uid", required=True)
    p_recall.add_argument("--reason", required=True)
    p_recall.add_argument("--hotline", default=DEFAULT_RECALL_HOTLINE)
    p_recall.add_argument("--guidance", default=DEFAULT_RECALL_GUIDANCE)
    p_recall.add_argument("--base-url", default=DEFAULT_BASE_URL)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    conn = get_db_connection()
    try:
        if args.command == "sync":
            summary = sync_all_targets(
                conn, base_url=args.base_url, targets=tuple(args.targets)
            )
            print(f"=== ADAPTER SYNC COMPLETED (base_url={args.base_url}) ===")
            print(
                f"Total={summary.total_sent} | SUCCESS={summary.success_count} | "
                f"SKIPPED_409={summary.skipped_409_count} | RETRY_503={summary.retry_503_count} | "
                f"FAILED={summary.failed_count}"
            )
            for tgt, counts in summary.by_target.items():
                print(f"  - {tgt:<14}: {counts}")
        elif args.command == "retry":
            res = process_retry_queue(
                conn, base_url=args.base_url, force_now=args.force_now
            )
            print(f"=== RETRY QUEUE WORKER COMPLETED (force_now={args.force_now}) ===")
            print(
                f"Processed={res.processed} | SUCCEEDED={res.succeeded} | "
                f"STILL_PENDING={res.still_pending} | DEAD_LETTER={res.dead_lettered} | "
                f"FAILED_4XX={res.failed_non_retryable}"
            )
        elif args.command == "recall":
            rec = trigger_recall_alert(
                conn,
                batch_uid=args.batch_uid,
                recall_reason=args.reason,
                contact_hotline=args.hotline,
                action_guidance=args.guidance,
                base_url=args.base_url,
            )
            print("=== RECALL ALERT EXECUTED ===")
            print(
                f"batch_uid={rec.batch_uid} | gtin_14={rec.gtin_14} | "
                f"db_recall_status={rec.db_recall_status} | "
                f"http_status={rec.http_status} | sync_outcome={rec.sync_outcome} | "
                f"uid={rec.returned_uid_link}"
            )
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
