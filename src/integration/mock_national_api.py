"""FastAPI Mock National Traceability Platform Server (VNPC / National TXNG / E-Label).

Implements all 8 business & admin endpoints defined in docs/phase5_integration/API_Contract.yaml
(OpenAPI 3.0.3) plus GET /health, sharing strict Pydantic v2 models (extra='forbid')
from src.integration.schemas.

Legal & Technical Alignment:
- Decree 37/2026/ND-CP:
  * Art. 23 Cl. 5 & Cl. 9: 9-field Regulator/Portal View & retention governance
  * Art. 23 Cl. 7: 7-field Public Consumer View (product_image_url, applied_standard)
  * Art. 52 Cl. 6: No-login public access on GET /api/v1/e-label/{gtin_14}/{batch_ai10}
  * Art. 52 Cl. 7: Real-time public recall warning via POST /api/v1/e-label/recall-alert
  * Art. 53 Cl. 3: Minimum retention >= expiry_date + 12 months
- Decree 372/2026/ND-CP: Automated GS1 Digital Link UID generation (/01/.../10/..., /00/..., /251/...)
- Resilience & Idempotency Testing: HTTP 409 Conflict (ERR-11) & HTTP 503 Fault Injection (ERR-12)

Usage:
    py -m src.integration.mock_national_api
    py -m uvicorn src.integration.mock_national_api:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, Header, status
from fastapi.responses import JSONResponse

from src.db import get_db_connection
from src.integration.schemas import (
    ErrorResponse,
    FaultModeRequest,
    FaultModeResponse,
    GenealogyEdgePayload,
    HandlingUnitPayload,
    MassBalanceSummaryPayload,
    MockResetResponse,
    PublicConsumerLabelPayload,
    PublicConsumerLabelPublishResponse,
    RecallAlertPayload,
    RecallAlertResponse,
    RegulatorBatchDossierResponse,
    RegulatorCteEventPayload,
    RegulatorCteEventResponse,
    TargetSystem,
    VnpcProductPayload,
    VnpcProductResponse,
)

VN_TZ = timezone(timedelta(hours=7))
UID_DOMAIN = "https://id.txng.gov.vn"
logger = logging.getLogger(__name__)
_BOOTSTRAP_IN_PROGRESS = False
_BOOTSTRAP_DONE = False


@contextmanager
def suspend_startup_bootstrap() -> Iterator[None]:
    """Temporarily disable startup bootstrap for internal in-process TestClient calls."""
    global _BOOTSTRAP_IN_PROGRESS
    prev = _BOOTSTRAP_IN_PROGRESS
    _BOOTSTRAP_IN_PROGRESS = True
    try:
        yield
    finally:
        _BOOTSTRAP_IN_PROGRESS = prev


def _now_vn() -> datetime:
    return datetime.now(tz=VN_TZ)


class MockNationalState:
    """In-memory state container for Mock VNPC, National TXNG Portal, and E-Label."""

    def __init__(self) -> None:
        self.vnpc_products: dict[str, VnpcProductPayload] = {}
        self.cte_events: dict[str, RegulatorCteEventPayload] = {}
        self.event_uids: dict[str, str] = {}
        self.e_labels: dict[tuple[str, str], PublicConsumerLabelPayload] = {}
        self.idempotency_keys: set[str] = set()
        self.fault_simulate_503: bool = False
        self.fault_target_system: TargetSystem | None = None

    def reset(self) -> int:
        """Clear all stored records, idempotency keys, and fault flags; return cleared count."""
        cleared = (
            len(self.vnpc_products)
            + len(self.cte_events)
            + len(self.e_labels)
            + len(self.idempotency_keys)
        )
        self.vnpc_products.clear()
        self.cte_events.clear()
        self.event_uids.clear()
        self.e_labels.clear()
        self.idempotency_keys.clear()
        self.fault_simulate_503 = False
        self.fault_target_system = None
        return cleared

    def counts(self) -> dict[str, int]:
        return {
            "vnpc_products": len(self.vnpc_products),
            "cte_events": len(self.cte_events),
            "e_labels": len(self.e_labels),
            "idempotency_keys": len(self.idempotency_keys),
        }


state = MockNationalState()


def _check_db_ready() -> bool:
    """Fast connectivity probe for Render /health check."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            row = cur.fetchone()
            return row is not None and int(row[0]) == 1
    except Exception:
        return False
    finally:
        if conn is not None:
            conn.close()


def _hydrate_mock_state_from_db() -> None:
    """Hydrate in-memory mock collections from PostgreSQL without resetting DB data."""
    from src.web.portal_router import _ensure_elabels_hydrated

    _ensure_elabels_hydrated()

    if state.vnpc_products and state.cte_events:
        return

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('integration.int_audit_log')")
            reg = cur.fetchone()
            if not reg or reg[0] is None:
                return

            cur.execute(
                """
                SELECT target_system, idempotency_key, request_payload_sanitized, returned_uid_link
                FROM integration.int_audit_log
                WHERE sync_outcome = 'SUCCESS'
                ORDER BY audit_id ASC
                """
            )
            for target_sys, idem_key, payload_json, uid_link in cur.fetchall():
                if idem_key:
                    state.idempotency_keys.add(str(idem_key))
                if not isinstance(payload_json, dict):
                    continue
                try:
                    if target_sys == "VNPC" and not state.vnpc_products.get(
                        str(payload_json.get("gtin_14", ""))
                    ):
                        vnpc_obj = VnpcProductPayload.model_validate(payload_json)
                        state.vnpc_products[vnpc_obj.gtin_14] = vnpc_obj
                    elif target_sys == "NATIONAL_TXNG":
                        ev_id = str(payload_json.get("event_id", ""))
                        if ev_id and ev_id not in state.cte_events:
                            cte_obj = RegulatorCteEventPayload.model_validate(payload_json)
                            state.cte_events[cte_obj.event_id] = cte_obj
                            if uid_link:
                                state.event_uids[cte_obj.event_id] = str(uid_link)
                except Exception:
                    continue
    finally:
        conn.close()


def _bootstrap_cloud_demo_if_needed() -> None:
    """Smart Cloud Startup: seed empty DB once; otherwise hydrate memory cleanly on wake."""
    global _BOOTSTRAP_IN_PROGRESS, _BOOTSTRAP_DONE

    if _BOOTSTRAP_IN_PROGRESS or _BOOTSTRAP_DONE:
        return
    if os.getenv("PYTEST_CURRENT_TEST"):
        return
    if os.getenv("AUTO_BOOTSTRAP_ON_STARTUP", "true").strip().lower() == "false":
        return

    _BOOTSTRAP_IN_PROGRESS = True
    try:
        needs_seed = True
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT to_regclass('canonical.can_batches'),
                           to_regclass('bi.fact_integration_audit')
                    """
                )
                reg_row = cur.fetchone()
                if reg_row and reg_row[0] is not None and reg_row[1] is not None:
                    cur.execute("SELECT COUNT(*) FROM canonical.can_batches")
                    b_row = cur.fetchone()
                    cur.execute("SELECT COUNT(*) FROM bi.fact_integration_audit")
                    a_row = cur.fetchone()
                    if (b_row and int(b_row[0]) > 0) and (a_row and int(a_row[0]) > 0):
                        needs_seed = False
        finally:
            conn.close()

        if needs_seed:
            logger.info("Cloud bootstrap: empty database detected; running prepare_bi_demo(mode='dirty').")
            from src.prepare_bi_demo import prepare_bi_demo

            prepare_bi_demo(mode="dirty")
        else:
            logger.info("Cloud bootstrap: existing Showcase data found; hydrating in-memory state.")
            _hydrate_mock_state_from_db()
        _BOOTSTRAP_DONE = True
    except Exception as exc:
        logger.warning("Cloud startup bootstrap skipped due to transient error: %s", exc)
    finally:
        _BOOTSTRAP_IN_PROGRESS = False


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """FastAPI lifespan hook for zero-touch Cloud deployment bootstrap."""
    _bootstrap_cloud_demo_if_needed()
    yield


app = FastAPI(
    title="Mock Vietnam National Traceability Platform (VNPC / Cổng TXNG / Nhãn điện tử NĐ 372)",
    version="1.1.0",
    lifespan=lifespan,
    description=(
        "Mock National Platform giả lập 3 hệ thống đích cho dự án **SAP-to-Vietnam Traceability Bridge**:\n\n"
        "- **VNPC (`vnpc.gs1.gov.vn` Mock):** Đăng ký danh mục sản phẩm GTIN-14 tiền tố `893`.\n"
        "- **Cổng TXNG Quốc gia (`NATIONAL_TXNG`):** Tiếp nhận 5 loại CTE chuẩn TCVN 12850, "
        "cấp mã **UID GS1 Digital Link** (NĐ 372/2026/NĐ-CP) và phục vụ hồ sơ **9 trường "
        "Regulator View** (Khoản 5 & Khoản 9 Điều 23 NĐ 37/2026/NĐ-CP; lưu trữ >= 12 tháng "
        "sau HSD theo Khoản 3 Điều 53).\n"
        "- **Nhãn điện tử (`E_LABEL`):** Công bố **7 trường Public Consumer View** "
        "(Khoản 7 Điều 23 NĐ 37/2026/NĐ-CP), truy cập **không cần đăng nhập** (Khoản 6 Điều 52) "
        "và kích hoạt **cảnh báo thu hồi tức thời** (Khoản 7 Điều 52).\n"
        "- **Mock Admin:** Hỗ trợ bật/tắt lỗi `HTTP 503` (`ERR-12`), chặn trùng `HTTP 409` "
        "(`ERR-11`) và reset bộ nhớ cho kiểm thử tự động."
    ),
)


def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    *,
    idempotency_key: str | None = None,
    detail: str | None = None,
) -> JSONResponse:
    envelope = ErrorResponse(
        status_code=status_code,
        error_code=error_code,
        message=message,
        idempotency_key=idempotency_key,
        detail=detail,
        timestamp=_now_vn(),
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump(mode="json"))


def _validate_write_guards(
    target_system: TargetSystem,
    x_idempotency_key: str,
) -> JSONResponse | None:
    """Enforce mandatory write-API checks in strict order: Blank Header -> 503 -> 409."""
    cleaned_key = x_idempotency_key.strip()
    if not cleaned_key:
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "MISSING_IDEMPOTENCY_KEY",
            "Header 'X-Idempotency-Key' must be a non-empty string.",
        )

    # 1. Fault Injection (HTTP 503) checked BEFORE idempotency so retries reuse the same key
    if state.fault_simulate_503 and (
        state.fault_target_system is None or state.fault_target_system == target_system
    ):
        return _error_response(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "SERVICE_UNAVAILABLE",
            f"Simulated HTTP 503 maintenance outage on target system '{target_system}'.",
            idempotency_key=cleaned_key,
            detail="Persist sanitized payload to integration.int_retry_queue for exponential-backoff replay.",
        )

    # 2. Idempotency Guard (HTTP 409 Conflict)
    if cleaned_key in state.idempotency_keys:
        return _error_response(
            status.HTTP_409_CONFLICT,
            "DUPLICATE_IDEMPOTENCY_KEY",
            f"Idempotency key '{cleaned_key}' has already been processed.",
            idempotency_key=cleaned_key,
            detail="Duplicate write rejected safely without creating duplicate records.",
        )

    return None


def _generate_uid_digital_link(payload: RegulatorCteEventPayload) -> str:
    """Generate Decree 372/2026 GS1 Digital Link UID from a validated CTE payload."""
    # Priority 1: Handling Unit SSCC-18 on PACKING_TRANSFER
    if payload.cte_type == "PACKING_TRANSFER":
        if payload.handling_units:
            return f"{UID_DOMAIN}/00/{payload.handling_units[0].sscc_18}"
        for item in payload.items:
            if item.sscc_18:
                return f"{UID_DOMAIN}/00/{item.sscc_18}"

    # Priority 2: Finished Goods batch carrying GTIN-14 (OUTPUT -> SHIPPED -> MOVED -> others)
    role_priority = {"OUTPUT": 0, "SHIPPED": 1, "MOVED": 2, "INPUT": 3, "SCRAP": 4}
    gtin_items = [
        item
        for item in payload.items
        if item.gtin_14 and item.batch_uid and item.item_role != "PROCESS_LOSS"
    ]
    if gtin_items:
        gtin_items.sort(key=lambda it: role_priority.get(it.item_role, 99))
        chosen = gtin_items[0]
        batch_ai10 = (chosen.batch_uid or "").split("#", 1)[-1]
        return f"{UID_DOMAIN}/01/{chosen.gtin_14}/10/{batch_ai10}"

    # Priority 3: Raw Material batch without GTIN (AI 251 / internal raw batch reference)
    for item in payload.items:
        if item.item_role != "PROCESS_LOSS" and item.batch_uid:
            batch_ai10 = item.batch_uid.split("#", 1)[-1]
            return f"{UID_DOMAIN}/251/{batch_ai10}"

    return f"{UID_DOMAIN}/251/{payload.event_id}"


def _event_mentions_batch(event: RegulatorCteEventPayload, batch_uid: str) -> bool:
    if any(item.batch_uid == batch_uid for item in event.items):
        return True
    if any(
        edge.parent_batch_uid == batch_uid or edge.child_batch_uid == batch_uid
        for edge in event.genealogy_edges
    ):
        return True
    if any(hu.batch_uid == batch_uid for hu in event.handling_units):
        return True
    return False


# =============================================================================
# System Health Check
# =============================================================================


@app.get("/health", tags=["System"], summary="Kiểm tra trạng thái hoạt động của Mock Server")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "db_ready": _check_db_ready(),
        "simulate_503": state.fault_simulate_503,
        "fault_target_system": state.fault_target_system,
        "counts": state.counts(),
        "timestamp": _now_vn().isoformat(),
    }


# =============================================================================
# Group 1: VNPC (vnpc.gs1.gov.vn Mock)
# =============================================================================


@app.post(
    "/api/v1/vnpc/products",
    tags=["VNPC"],
    status_code=status.HTTP_201_CREATED,
    response_model=VnpcProductResponse,
    summary="Đăng ký thông tin sản phẩm GTIN-14 tiền tố 893 lên VNPC",
)
def register_vnpc_product(
    payload: VnpcProductPayload,
    x_idempotency_key: str = Header(..., alias="X-Idempotency-Key", min_length=1, max_length=160),
) -> VnpcProductResponse | JSONResponse:
    guard = _validate_write_guards("VNPC", x_idempotency_key)
    if guard is not None:
        return guard

    cleaned_key = x_idempotency_key.strip()
    state.vnpc_products[payload.gtin_14] = payload
    state.idempotency_keys.add(cleaned_key)

    return VnpcProductResponse(
        vnpc_registration_id=f"VNPC-893-{payload.gtin_14[-6:]}",
        gtin_14=payload.gtin_14,
        status="REGISTERED",
        registered_at=_now_vn(),
    )


# =============================================================================
# Group 2: National TXNG Portal (Regulator / Portal View — 9 fields Art. 23 Cl. 5)
# =============================================================================


@app.post(
    "/api/v1/national-txng/cte-events",
    tags=["National TXNG"],
    status_code=status.HTTP_201_CREATED,
    response_model=RegulatorCteEventResponse,
    summary="Tiếp nhận sự kiện CTE chuẩn TCVN 12850 & cấp mã UID GS1 Digital Link (NĐ 372)",
)
def ingest_national_txng_cte_event(
    payload: RegulatorCteEventPayload,
    x_idempotency_key: str = Header(..., alias="X-Idempotency-Key", min_length=1, max_length=160),
) -> RegulatorCteEventResponse | JSONResponse:
    guard = _validate_write_guards("NATIONAL_TXNG", x_idempotency_key)
    if guard is not None:
        return guard

    cleaned_key = x_idempotency_key.strip()
    uid_link = _generate_uid_digital_link(payload)

    state.cte_events[payload.event_id] = payload
    state.event_uids[payload.event_id] = uid_link
    state.idempotency_keys.add(cleaned_key)

    return RegulatorCteEventResponse(
        event_id=payload.event_id,
        idempotency_key=cleaned_key,
        status="ACCEPTED",
        uid_digital_link=uid_link,
        retention_until_date=payload.retention_until_date,
        recorded_at=_now_vn(),
    )


@app.get(
    "/api/v1/national-txng/batches/{batch_uid}/regulator-view",
    tags=["National TXNG"],
    status_code=status.HTTP_200_OK,
    response_model=RegulatorBatchDossierResponse,
    summary="Tra cứu hồ sơ 9 trường đầy đủ cho cơ quan quản lý/thanh tra (Khoản 5 Điều 23 NĐ 37)",
)
def get_regulator_batch_view(batch_uid: str) -> RegulatorBatchDossierResponse | JSONResponse:
    related_events = sorted(
        (ev for ev in state.cte_events.values() if _event_mentions_batch(ev, batch_uid)),
        key=lambda ev: ev.event_ts,
    )
    if not related_events:
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "BATCH_NOT_FOUND",
            f"No traceability CTE events found for batch_uid '{batch_uid}'.",
            detail="Ensure '#' in batch_uid is URL-encoded as '%23' when querying via HTTP.",
        )

    matnr, _, batch_ai10 = batch_uid.partition("#")
    if not batch_ai10:
        batch_ai10 = batch_uid

    # Resolve GTIN-14 if batch is Finished Goods (FERT)
    gtin_14: str | None = None
    for ev in related_events:
        for item in ev.items:
            if item.batch_uid == batch_uid and item.gtin_14:
                gtin_14 = item.gtin_14
                break
        if gtin_14:
            break

    label: PublicConsumerLabelPayload | None = (
        state.e_labels.get((gtin_14, batch_ai10)) if gtin_14 else None
    )
    vnpc: VnpcProductPayload | None = state.vnpc_products.get(gtin_14) if gtin_14 else None

    mtart = "FERT" if (gtin_14 is not None or matnr.startswith("FG-")) else "ROH"
    uid_link = (
        label.uid_digital_link
        if label
        else (
            f"{UID_DOMAIN}/01/{gtin_14}/10/{batch_ai10}"
            if gtin_14
            else f"{UID_DOMAIN}/251/{batch_ai10}"
        )
    )

    latest_ev = related_events[-1]
    product_name = (
        (label.product_name if label else None)
        or (vnpc.product_name if vnpc else None)
        or next((ev.product_name for ev in reversed(related_events) if ev.product_name), None)
        or matnr
    )
    product_image_url = (
        (label.product_image_url if label else None)
        or (vnpc.product_image_url if vnpc else None)
        or next(
            (ev.product_image_url for ev in reversed(related_events) if ev.product_image_url),
            None,
        )
    )
    producer_name = label.producer_name if label else latest_ev.producer_name
    producer_address = label.producer_address if label else latest_ev.producer_address
    producer_gln = (
        label.producer_gln
        if label
        else (vnpc.producer_gln if vnpc else latest_ev.location_gln)
    )
    origin_province = label.origin_province if label else latest_ev.origin_province
    applied_standard = label.applied_standard if label else latest_ev.applied_standard

    manufacture_date: date = (
        label.manufacture_date
        if label
        else next(
            (ev.manufacture_date for ev in related_events if ev.manufacture_date is not None),
            related_events[0].event_ts.date(),
        )
    )
    expiry_date: date = (
        label.expiry_date
        if label
        else next(
            (ev.expiry_date for ev in reversed(related_events) if ev.expiry_date is not None),
            manufacture_date + timedelta(days=14),
        )
    )
    retention_until_date: date = max(
        [ev.retention_until_date for ev in related_events]
        + ([label.retention_until_date] if label else [])
    )

    # Deduplicate genealogy edges & handling units linked to this batch
    seen_edges: set[tuple[str, str, str]] = set()
    genealogy_edges: list[GenealogyEdgePayload] = []
    mass_balance: MassBalanceSummaryPayload | None = None
    seen_hus: set[tuple[str, str, str]] = set()
    handling_units: list[HandlingUnitPayload] = []

    for ev in related_events:
        if ev.mass_balance_summary is not None:
            mass_balance = ev.mass_balance_summary
        for edge in ev.genealogy_edges:
            if edge.parent_batch_uid == batch_uid or edge.child_batch_uid == batch_uid:
                ekey = (edge.parent_batch_uid, edge.child_batch_uid, edge.aufnr)
                if ekey not in seen_edges:
                    seen_edges.add(ekey)
                    genealogy_edges.append(edge)
        for hu in ev.handling_units:
            if hu.batch_uid == batch_uid:
                hkey = (hu.sscc_18, hu.batch_uid, hu.vbeln)
                if hkey not in seen_hus:
                    seen_hus.add(hkey)
                    handling_units.append(hu)

    puc_code = ";".join(label.puc_codes) if label else None
    cert_std = label.cert_standard if label else (vnpc.cert_standard if vnpc else None)
    moisture_pct: Decimal | None = label.moisture_pct if label else None

    return RegulatorBatchDossierResponse(
        batch_uid=batch_uid,
        matnr=matnr,
        mtart=mtart,
        product_name=product_name,
        product_image_url=product_image_url,
        gtin_14=gtin_14,
        batch_ai10=batch_ai10,
        uid_digital_link=uid_link,
        producer_name=producer_name,
        producer_address=producer_address,
        producer_gln=producer_gln,
        origin_province=origin_province,
        manufacture_date=manufacture_date,
        expiry_date=expiry_date,
        retention_until_date=retention_until_date,
        applied_standard=applied_standard,
        puc_code=puc_code,
        cert_std=cert_std,
        moisture_pct=moisture_pct,
        qa_status="PASSED",
        recall_status=label.recall_status if label else "ACTIVE",
        recall_reason=label.recall_reason if label else None,
        cte_events=related_events,
        genealogy_edges=genealogy_edges,
        mass_balance_summary=mass_balance,
        handling_units=handling_units,
    )


# =============================================================================
# Group 3: E-Label (Public Consumer View — 7 fields Art. 23 Cl. 7, Art. 52 Cl. 6-7)
# =============================================================================


@app.post(
    "/api/v1/e-label/publish",
    tags=["E-Label"],
    status_code=status.HTTP_201_CREATED,
    response_model=PublicConsumerLabelPublishResponse,
    summary="Xuất bản/cập nhật Nhãn điện tử công khai 7 trường cho lô thành phẩm (Khoản 7 Điều 23)",
)
def publish_public_e_label(
    payload: PublicConsumerLabelPayload,
    x_idempotency_key: str = Header(..., alias="X-Idempotency-Key", min_length=1, max_length=160),
) -> PublicConsumerLabelPublishResponse | JSONResponse:
    guard = _validate_write_guards("E_LABEL", x_idempotency_key)
    if guard is not None:
        return guard

    cleaned_key = x_idempotency_key.strip()
    state.e_labels[(payload.gtin_14, payload.batch_ai10)] = payload
    state.idempotency_keys.add(cleaned_key)

    return PublicConsumerLabelPublishResponse(
        gtin_14=payload.gtin_14,
        batch_ai10=payload.batch_ai10,
        uid_digital_link=payload.uid_digital_link,
        public_url=f"/api/v1/e-label/{payload.gtin_14}/{payload.batch_ai10}",
        status="PUBLISHED",
        published_at=_now_vn(),
    )


@app.get(
    "/api/v1/e-label/{gtin_14}/{batch_ai10}",
    tags=["E-Label"],
    status_code=status.HTTP_200_OK,
    response_model=PublicConsumerLabelPayload,
    summary="Tra cứu Nhãn điện tử công khai không cần đăng nhập (Khoản 6 Điều 52 & Khoản 7 Điều 23)",
)
def get_public_consumer_e_label(
    gtin_14: str,
    batch_ai10: str,
) -> PublicConsumerLabelPayload | JSONResponse:
    label = state.e_labels.get((gtin_14.strip(), batch_ai10.strip()))
    if label is None:
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "ELABEL_NOT_FOUND",
            f"Public E-Label not found for GTIN '{gtin_14}' and batch '{batch_ai10}'.",
        )
    return label


@app.post(
    "/api/v1/e-label/recall-alert",
    tags=["E-Label"],
    status_code=status.HTTP_200_OK,
    response_model=RecallAlertResponse,
    summary="Kích hoạt cảnh báo thu hồi công khai trên Nhãn điện tử (Khoản 7 Điều 52 NĐ 37)",
)
def publish_recall_alert(
    payload: RecallAlertPayload,
    x_idempotency_key: str = Header(..., alias="X-Idempotency-Key", min_length=1, max_length=160),
) -> RecallAlertResponse | JSONResponse:
    guard = _validate_write_guards("E_LABEL", x_idempotency_key)
    if guard is not None:
        return guard

    key = (payload.gtin_14, payload.batch_ai10)
    existing = state.e_labels.get(key)
    if existing is None:
        # Do NOT burn idempotency key if label has not been published yet
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "ELABEL_NOT_FOUND",
            f"Cannot trigger recall alert: E-Label for ({payload.gtin_14}, {payload.batch_ai10}) is not published.",
            idempotency_key=x_idempotency_key.strip(),
        )

    combined_reason = (
        f"{payload.recall_reason} | Hotline: {payload.contact_hotline} | "
        f"Hướng dẫn: {payload.action_guidance}"
    )
    if len(combined_reason) > 500:
        combined_reason = combined_reason[:497] + "..."

    updated = existing.model_copy(
        update={
            "recall_status": "RECALLED",
            "recall_reason": combined_reason,
            "recalled_at": payload.recalled_at,
        }
    )
    state.e_labels[key] = updated
    state.idempotency_keys.add(x_idempotency_key.strip())

    return RecallAlertResponse(
        gtin_14=updated.gtin_14,
        batch_ai10=updated.batch_ai10,
        uid_digital_link=updated.uid_digital_link,
        recall_status="RECALLED",
        recall_reason=combined_reason,
        recalled_at=payload.recalled_at,
        alert_published_at=_now_vn(),
    )


# =============================================================================
# Group 4: Mock Fault Injection Admin (UC-03 / ERR-12 & pytest harness)
# =============================================================================


@app.post(
    "/api/v1/mock-admin/fault-mode",
    tags=["Mock Admin"],
    status_code=status.HTTP_200_OK,
    response_model=FaultModeResponse,
    summary="Bật/tắt chế độ giả lập lỗi HTTP 503 Service Unavailable (ERR-12)",
)
def set_mock_fault_mode(payload: FaultModeRequest) -> FaultModeResponse:
    state.fault_simulate_503 = payload.simulate_503
    state.fault_target_system = payload.target_system if payload.simulate_503 else None
    return FaultModeResponse(
        simulate_503=state.fault_simulate_503,
        target_system=state.fault_target_system,
        updated_at=_now_vn(),
    )


@app.post(
    "/api/v1/mock-admin/reset",
    tags=["Mock Admin"],
    status_code=status.HTTP_200_OK,
    response_model=MockResetResponse,
    summary="Reset toàn bộ bộ nhớ trạng thái Mock Server cho chu kỳ kiểm thử sạch",
)
def reset_mock_state() -> MockResetResponse:
    cleared = state.reset()
    return MockResetResponse(
        status="RESET_OK",
        cleared_records=cleared,
        reset_at=_now_vn(),
    )


# Mount Clean Core Web Portal (/portal), Public E-Label UI (/e-label) & AI Copilot API
from src.web.portal_router import copilot_router, router as portal_router

app.include_router(portal_router)
app.include_router(copilot_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.integration.mock_national_api:app", host="127.0.0.1", port=8000, reload=False)
