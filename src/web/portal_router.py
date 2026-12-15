"""Clean Core Web Portal (SAP CSV Drop Zone) & Public Consumer E-Label UI Router.

Provides browser-facing HTML views mounted directly alongside the FastAPI Mock
National Platform (/api/v1/* & /docs):
- GET  /                              -> Redirects to /portal
- GET  /portal                        -> Clean Core Operations & SAP CSV Extract Drop Zone
- POST /portal/run-upload             -> Base Clean + Overlay CSV upload -> full ETL + BI + API Sync
- POST /portal/run-preset             -> 1-click preset runner (raw_clean / raw_dirty)
- POST /portal/recall                 -> Live UC-04 recall trigger updating PostgreSQL + Public E-Label
- GET  /e-label                       -> Public Consumer E-Label catalog (6 FERT batches + inline SVG QR)
- GET  /e-label/{gtin_14}/{batch_ai10} -> Mobile-first Public Consumer E-Label (Decree 37 Art. 23 Cl. 7)

All POST routes are synchronous `def` handlers using in-process `TestClient(request.app)`
to prevent single-worker uvicorn TCP self-loopback deadlocks.
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import segno
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.testclient import TestClient

from src.copilot.traceability_copilot import (
    CopilotAskRequest,
    CopilotAskResponse,
    ask_traceability_copilot,
)
from src.db import PROJECT_ROOT, get_db_connection
from src.dq.gs1_utils import is_valid_batch_ai10, is_valid_gtin
from src.integration.destination_adapter import (
    APPLIED_STANDARD,
    PRODUCER_ADDRESS,
    PRODUCER_GLN,
    PRODUCER_NAME,
    ORIGIN_PROVINCE,
    PROCESS_SUMMARY,
    UID_DOMAIN,
    _product_image_url,
    sync_all_targets,
    trigger_recall_alert,
)
from src.integration.schemas import PublicConsumerLabelPayload
from src.prepare_bi_demo import apply_bi_star_schema
from src.run_pipeline import run_pipeline
from src.seed_data import STAGING_TABLES

VN_TZ = timezone(timedelta(hours=7))
MOCK_BASE_URL = "http://mockserver"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB per CSV file
CLEAN_BASELINE_DIR = PROJECT_ROOT / "data" / "raw_clean"
RUNTIME_UPLOADS_DIR = PROJECT_ROOT / "data" / "runtime_uploads"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

ALLOWED_STAGING_FILES: dict[str, str] = {f"{table}.csv": table for table in STAGING_TABLES}

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
router = APIRouter(include_in_schema=False)
copilot_router = APIRouter(tags=["AI Copilot"])
_PIPELINE_LOCK = threading.Lock()


def _resolve_public_base_url(request: Request) -> str:
    """Resolve HTTPS-aware public base URL for mobile-scannable QR codes."""
    env_base = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if env_base:
        return env_base

    base = str(request.base_url).rstrip("/")
    fwd_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    fwd_host = (
        request.headers.get("x-forwarded-host", "").split(",")[0].strip()
        or request.headers.get("host", "").strip()
    )
    if fwd_proto == "https":
        if fwd_host:
            return f"https://{fwd_host}"
        if base.startswith("http://"):
            return "https://" + base[len("http://") :]
    return base


def _extract_client_ip(request: Request) -> str:
    """Extract originating client IP behind Render/Cloud reverse proxies."""
    fwd_for = request.headers.get("x-forwarded-for", "").strip()
    if fwd_for:
        first_ip = fwd_for.split(",")[0].strip()
        if first_ip:
            return first_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _now_vn() -> datetime:
    return datetime.now(tz=VN_TZ)


def _make_qr_svg(target_url: str) -> str:
    """Generate a responsive inline SVG QR code with viewBox (no fixed-size crop)."""
    qr = segno.make(target_url, error="l")
    svg = qr.svg_inline(
        border=4,
        dark="#000000",
        light="#FFFFFF",
        omitsize=True,
    )
    if "<svg " in svg and "preserveAspectRatio=" not in svg:
        svg = svg.replace("<svg ", '<svg preserveAspectRatio="xMidYMid meet" ', 1)
    return svg


def _expected_csv_headers(filename: str) -> list[str]:
    baseline_path = CLEAN_BASELINE_DIR / filename
    with baseline_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        return next(reader)


def _ensure_elabels_hydrated() -> None:
    """Auto-hydrate in-memory state.e_labels from PostgreSQL if empty on fresh uvicorn boot."""
    from src.integration.mock_national_api import state

    if state.e_labels:
        return

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Verify canonical.can_batches exists and has FERT rows
            cur.execute(
                """
                SELECT to_regclass('canonical.can_batches'),
                       to_regclass('canonical.v_backward_trace')
                """
            )
            reg_row = cur.fetchone()
            if not reg_row or reg_row[0] is None or reg_row[1] is None:
                return

            cur.execute(
                """
                SELECT b.batch_uid, b.matnr, COALESCE(m.maktx, b.matnr) AS product_name,
                       COALESCE(m.ntgew, 0.250) AS net_weight_kg,
                       TRIM(b.gtin_14) AS gtin_14, b.batch_ai10,
                       b.hsdat, b.vfdat, b.retention_until_date,
                       COALESCE(b.moisture_pct, 12.50) AS moisture_pct,
                       b.recall_status, b.recall_reason
                FROM canonical.can_batches b
                LEFT JOIN staging.stg_mara m ON m.matnr = b.matnr
                WHERE b.mtart = 'FERT'
                  AND b.gtin_14 IS NOT NULL
                ORDER BY b.batch_ai10
                """
            )
            fert_rows = cur.fetchall()
            if not fert_rows:
                return

            # Collect origin PUC codes & cert standards per FG batch via v_backward_trace
            cur.execute(
                """
                SELECT fg_batch_uid, puc_code, cert_std
                FROM canonical.v_backward_trace
                ORDER BY fg_batch_uid, puc_code
                """
            )
            pucs_by_fg: dict[str, list[str]] = {}
            certs_by_fg: dict[str, list[str]] = {}
            for fg_uid, puc, cert in cur.fetchall():
                if puc:
                    bucket = pucs_by_fg.setdefault(fg_uid, [])
                    if puc not in bucket:
                        bucket.append(puc)
                if cert:
                    cbucket = certs_by_fg.setdefault(fg_uid, [])
                    if cert not in cbucket:
                        cbucket.append(cert)

            # Check latest E-Label recall timestamp & UID link in int_audit_log if present
            uid_by_batch: dict[str, str] = {}
            recalled_at_by_batch: dict[str, datetime] = {}
            cur.execute(
                """
                SELECT request_payload_sanitized->>'batch_ai10',
                       request_payload_sanitized->>'uid_digital_link',
                       synced_at,
                       event_id
                FROM integration.int_audit_log
                WHERE target_system = 'E_LABEL'
                  AND sync_outcome = 'SUCCESS'
                ORDER BY synced_at DESC
                """
            )
            for b_ai10, uid_val, synced_ts, ev_id in cur.fetchall():
                if b_ai10 and uid_val and b_ai10 not in uid_by_batch:
                    uid_by_batch[b_ai10] = uid_val
                if b_ai10 and ev_id is None and b_ai10 not in recalled_at_by_batch:
                    recalled_at_by_batch[b_ai10] = synced_ts

        for (
            batch_uid,
            matnr,
            product_name,
            net_weight_kg,
            gtin_14,
            batch_ai10,
            hsdat,
            vfdat,
            ret_date,
            moisture_pct,
            recall_status,
            recall_reason,
        ) in fert_rows:
            weight_dec = Decimal(str(net_weight_kg))
            pack_grams = int((weight_dec * Decimal("1000")).quantize(Decimal("1")))
            pack_spec = f"Gói {pack_grams}g (PAC)"
            puc_codes = pucs_by_fg.get(batch_uid) or ["VN-LAOT-0045"]
            certs = certs_by_fg.get(batch_uid) or ["GlobalGAP"]
            cert_standard = "/".join(certs)
            expected_uid = f"{UID_DOMAIN}/01/{gtin_14}/10/{batch_ai10}"
            candidate_uid = uid_by_batch.get(batch_ai10, expected_uid)
            uid_link = candidate_uid if f"/01/{gtin_14}/" in candidate_uid else expected_uid

            recalled_ts: datetime | None = None
            if recall_status == "RECALLED":
                recalled_ts = recalled_at_by_batch.get(batch_ai10, _now_vn())

            label = PublicConsumerLabelPayload(
                gtin_14=gtin_14,
                batch_ai10=batch_ai10,
                uid_digital_link=uid_link,
                product_name=product_name,
                product_image_url=_product_image_url(matnr),
                pack_spec=pack_spec,
                net_weight_kg=weight_dec,
                producer_name=PRODUCER_NAME,
                producer_address=PRODUCER_ADDRESS,
                producer_gln=PRODUCER_GLN,
                origin_province=ORIGIN_PROVINCE,
                puc_codes=puc_codes,
                manufacture_date=hsdat,
                expiry_date=vfdat,
                retention_until_date=ret_date,
                applied_standard=APPLIED_STANDARD,
                cert_standard=cert_standard,
                moisture_pct=Decimal(str(moisture_pct)),
                process_summary=PROCESS_SUMMARY,
                recall_status=recall_status,
                recall_reason=recall_reason,
                recalled_at=recalled_ts,
            )
            state.e_labels[(label.gtin_14, label.batch_ai10)] = label
    finally:
        conn.close()


def _fetch_portal_snapshot() -> dict[str, Any]:
    """Read live KPIs, DQ exceptions, Stage 1 Mass Balance & FERT batches from PostgreSQL."""
    kpis: dict[str, Any] = {
        "total_staging_records": 0,
        "dq_pass_rate_pct": 100.0,
        "open_exceptions": 0,
        "valid_gtin_pairs": 0,
        "total_gtin_pairs": 0,
        "valid_glns": 0,
        "total_glns": 0,
        "balanced_orders": 0,
        "total_orders": 0,
        "max_variance_kg": 0.0,
        "api_total_calls": 0,
        "api_success_calls": 0,
        "api_409_calls": 0,
        "api_503_calls": 0,
    }
    dq_exceptions: list[dict[str, Any]] = []
    prod_mass_balance: list[dict[str, Any]] = []
    fert_batches: list[dict[str, Any]] = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Ensure bi.kpi_dq_staging_metrics exists (fallback to direct staging counts if needed)
            cur.execute("SELECT to_regclass('bi.kpi_dq_staging_metrics')")
            bi_kpi_reg = cur.fetchone()
            if bi_kpi_reg and bi_kpi_reg[0] is not None:
                cur.execute(
                    """
                    SELECT total_staging_records, total_exceptions_open,
                           overall_dq_pass_rate_pct, valid_fert_gtin_pairs,
                           total_fert_gtin_pairs, valid_registered_glns,
                           total_registered_glns
                    FROM bi.kpi_dq_staging_metrics
                    """
                )
                row = cur.fetchone()
                if row is not None:
                    kpis["total_staging_records"] = int(row[0])
                    kpis["open_exceptions"] = int(row[1])
                    kpis["dq_pass_rate_pct"] = float(row[2]) * 100.0
                    kpis["valid_gtin_pairs"] = int(row[3])
                    kpis["total_gtin_pairs"] = int(row[4])
                    kpis["valid_glns"] = int(row[5])
                    kpis["total_glns"] = int(row[6])
            else:
                cur.execute("SELECT COUNT(*) FROM governance.dq_exceptions WHERE resolved_flag = FALSE")
                cnt_row = cur.fetchone()
                kpis["open_exceptions"] = int(cnt_row[0]) if cnt_row else 0

            # DQ exceptions list
            cur.execute(
                """
                SELECT rule_id, severity, source_table, record_key,
                       field_name, bad_value, error_message
                FROM governance.dq_exceptions
                ORDER BY rule_id, exception_id
                """
            )
            for r in cur.fetchall():
                dq_exceptions.append(
                    {
                        "rule_id": r[0],
                        "severity": r[1],
                        "source_table": r[2],
                        "record_key": r[3],
                        "field_name": r[4],
                        "bad_value": r[5],
                        "error_message": r[6],
                    }
                )

            # Stage 1 Production Mass Balance
            cur.execute("SELECT to_regclass('canonical.v_mass_balance_production')")
            mb_reg = cur.fetchone()
            if mb_reg and mb_reg[0] is not None:
                cur.execute(
                    """
                    SELECT aufnr, input_261_kg, output_101_kg, scrap_551_kg,
                           process_loss_kg, yield_pct, variance_kg, is_balanced
                    FROM canonical.v_mass_balance_production
                    ORDER BY aufnr
                    """
                )
                mb_rows = cur.fetchall()
                for r in mb_rows:
                    prod_mass_balance.append(
                        {
                            "aufnr": r[0],
                            "input_261_kg": float(r[1]),
                            "output_101_kg": float(r[2]),
                            "scrap_551_kg": float(r[3]),
                            "process_loss_kg": float(r[4]),
                            "yield_pct": float(r[5]),
                            "variance_kg": float(r[6]),
                            "is_balanced": bool(r[7]),
                        }
                    )
                kpis["total_orders"] = len(prod_mass_balance)
                kpis["balanced_orders"] = sum(1 for m in prod_mass_balance if m["is_balanced"])
                kpis["max_variance_kg"] = (
                    max(abs(m["variance_kg"]) for m in prod_mass_balance)
                    if prod_mass_balance
                    else 0.0
                )

            # API Audit summary
            cur.execute(
                """
                SELECT sync_outcome, COUNT(*)
                FROM integration.int_audit_log
                GROUP BY sync_outcome
                """
            )
            outcome_counts = {r[0]: int(r[1]) for r in cur.fetchall()}
            kpis["api_total_calls"] = sum(outcome_counts.values())
            kpis["api_success_calls"] = outcome_counts.get("SUCCESS", 0)
            kpis["api_409_calls"] = outcome_counts.get("SKIPPED_409", 0)
            kpis["api_503_calls"] = outcome_counts.get("RETRY_503", 0)

            # FERT Batches for Recall form & quick links
            cur.execute(
                """
                SELECT b.batch_uid, TRIM(b.gtin_14), b.batch_ai10,
                       COALESCE(m.maktx, b.matnr), b.recall_status
                FROM canonical.can_batches b
                LEFT JOIN staging.stg_mara m ON m.matnr = b.matnr
                WHERE b.mtart = 'FERT'
                  AND b.gtin_14 IS NOT NULL
                ORDER BY b.batch_ai10
                """
            )
            for r in cur.fetchall():
                fert_batches.append(
                    {
                        "batch_uid": r[0],
                        "gtin_14": r[1],
                        "batch_ai10": r[2],
                        "product_name": r[3],
                        "recall_status": r[4],
                    }
                )
    finally:
        conn.close()

    return {
        "kpis": kpis,
        "dq_exceptions": dq_exceptions,
        "prod_mass_balance": prod_mass_balance,
        "fert_batches": fert_batches,
        "allowed_files": list(ALLOWED_STAGING_FILES.keys()),
    }


def _render_portal(
    request: Request,
    *,
    status_code: int = 200,
    flash_level: str | None = None,
    flash_title: str | None = None,
    flash_message: str | None = None,
    flash_elabel_url: str | None = None,
) -> HTMLResponse:
    ctx = _fetch_portal_snapshot()
    ctx.update(
        {
            "active_nav": "portal",
            "flash_level": flash_level,
            "flash_title": flash_title,
            "flash_message": flash_message,
            "flash_elabel_url": flash_elabel_url,
        }
    )
    return templates.TemplateResponse(
        request=request,
        name="portal.html",
        context=ctx,
        status_code=status_code,
    )


def _sync_after_pipeline(request: Request) -> tuple[int, int]:
    """Apply BI Star Schema views & run in-process sync_all_targets (0 TCP loopback deadlock)."""
    from src.integration.mock_national_api import state, suspend_startup_bootstrap

    conn = get_db_connection()
    try:
        apply_bi_star_schema(conn)
        state.reset()
        with suspend_startup_bootstrap(), TestClient(
            request.app, base_url=MOCK_BASE_URL
        ) as inproc_client:
            sync_res = sync_all_targets(conn, base_url=MOCK_BASE_URL, client=inproc_client)
        return sync_res.success_count, sync_res.total_sent
    finally:
        conn.close()


# =============================================================================
# Web Portal Routes
# =============================================================================


@router.get("/")
def root_redirect() -> RedirectResponse:
    """Redirect root URL to the Clean Core Operations Portal."""
    return RedirectResponse(url="/portal", status_code=302)


@router.get("/portal", response_class=HTMLResponse)
def get_portal(request: Request) -> HTMLResponse:
    """Render the Clean Core Operations & SAP CSV Extract Drop Zone."""
    return _render_portal(request)


@router.post("/portal/run-upload", response_class=HTMLResponse)
def post_portal_upload(
    request: Request,
    files: list[UploadFile] = File(...),
) -> HTMLResponse:
    """Validate uploaded SAP staging CSVs (Base Clean + Overlay), run ETL + BI + in-process Sync."""
    valid_uploads = [f for f in files if f.filename and f.filename.strip()]
    if not valid_uploads:
        return _render_portal(
            request,
            status_code=400,
            flash_level="danger",
            flash_title="Tải lên không hợp lệ",
            flash_message="Vui lòng chọn ít nhất 1 file CSV hợp lệ thuộc danh sách 12 bảng stg_*.csv.",
        )

    if len(valid_uploads) > len(ALLOWED_STAGING_FILES):
        return _render_portal(
            request,
            status_code=400,
            flash_level="danger",
            flash_title="Vượt quá số lượng file cho phép",
            flash_message=f"Chỉ cho phép tải lên tối đa {len(ALLOWED_STAGING_FILES)} file stg_*.csv mỗi lượt.",
        )

    validated_payloads: dict[str, str] = {}
    for upload in valid_uploads:
        raw_name = (upload.filename or "").strip()
        safe_name = Path(raw_name).name
        if raw_name != safe_name or "/" in raw_name or "\\" in raw_name or ".." in raw_name:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Tên file không an toàn",
                flash_message=f"Từ chối tệp '{raw_name}': tên file không hợp lệ.",
            )

        if safe_name not in ALLOWED_STAGING_FILES:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Sai tên bảng Staging SAP",
                flash_message=(
                    f"Từ chối tệp '{safe_name}': chỉ chấp nhận đúng 12 tệp stg_*.csv "
                    f"({', '.join(ALLOWED_STAGING_FILES.keys())})."
                ),
            )

        if safe_name in validated_payloads:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Trùng tên tệp tải lên",
                flash_message=f"Tệp '{safe_name}' bị chọn trùng lặp trong cùng phiên tải lên.",
            )

        raw_bytes = upload.file.read(MAX_UPLOAD_BYTES + 1)
        if not raw_bytes:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Tệp CSV rỗng",
                flash_message=f"Tệp '{safe_name}' không có dữ liệu.",
            )
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Vượt giới hạn dung lượng",
                flash_message=f"Tệp '{safe_name}' vượt quá giới hạn tối đa 5 MB.",
            )

        try:
            decoded_text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Lỗi mã hóa UTF-8",
                flash_message=f"Tệp '{safe_name}' không đúng chuẩn mã hóa UTF-8.",
            )

        reader = csv.reader(io.StringIO(decoded_text))
        uploaded_headers = next(reader, None)
        expected_headers = _expected_csv_headers(safe_name)
        if uploaded_headers != expected_headers:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Sai cấu trúc Header cột SAP Staging",
                flash_message=(
                    f"Tệp '{safe_name}' sai header! Mong đợi: {expected_headers}; "
                    f"nhận được: {uploaded_headers}."
                ),
            )

        validated_payloads[safe_name] = decoded_text

    # Stage isolated Base Clean + Overlay directory under data/runtime_uploads/
    run_id_dir = f"{_now_vn().strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"
    upload_dir = RUNTIME_UPLOADS_DIR / run_id_dir

    with _PIPELINE_LOCK:
        upload_dir.mkdir(parents=True, exist_ok=True)
        try:
            for fname in ALLOWED_STAGING_FILES:
                shutil.copy2(CLEAN_BASELINE_DIR / fname, upload_dir / fname)
            for fname, content in validated_payloads.items():
                (upload_dir / fname).write_text(content, encoding="utf-8", newline="")

            summary = run_pipeline(mode="custom", custom_data_dir=upload_dir)
            synced_ok, synced_total = _sync_after_pipeline(request)
        except Exception as exc:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Lỗi thực thi Pipeline trên dữ liệu tải lên",
                flash_message=f"Không thể nạp dữ liệu vào PostgreSQL: {exc}",
            )
        finally:
            shutil.rmtree(upload_dir, ignore_errors=True)

    overlaid = ", ".join(sorted(validated_payloads.keys()))
    level = "success" if summary.dq_result.total_exceptions == 0 else "warning"
    return _render_portal(
        request,
        status_code=200,
        flash_level=level,
        flash_title="Hoàn tất Kiểm định & Đồng bộ CSV (Base Clean + Overlay)",
        flash_message=(
            f"Đã ghi đè {len(validated_payloads)} file ({overlaid}) vào {run_id_dir} | "
            f"Staging={summary.staging_rows_loaded} dòng | DQ Pass={summary.dq_result.overall_dq_pass_rate:.2f}% "
            f"({summary.dq_result.total_exceptions} lỗi bị cách ly) | "
            f"Mass Balance max variance={summary.prod_max_variance_kg:.3f} KG | "
            f"API Sync={synced_ok}/{synced_total} SUCCESS & đã làm mới 14 BI Views."
        ),
    )


@router.post("/portal/run-preset", response_class=HTMLResponse)
def post_portal_preset(
    request: Request,
    mode: str = Form(...),
) -> HTMLResponse:
    """One-click preset pipeline execution for clean (103 rows) or dirty (139 rows)."""
    cleaned_mode = mode.strip().lower()
    if cleaned_mode not in ("clean", "dirty"):
        return _render_portal(
            request,
            status_code=400,
            flash_level="danger",
            flash_title="Chế độ mẫu không hợp lệ",
            flash_message="Chỉ hỗ trợ mode='clean' hoặc mode='dirty'.",
        )

    with _PIPELINE_LOCK:
        summary = run_pipeline(mode=cleaned_mode)
        synced_ok, synced_total = _sync_after_pipeline(request)
    level = "success" if cleaned_mode == "clean" else "warning"
    return _render_portal(
        request,
        status_code=200,
        flash_level=level,
        flash_title=f"Đã chạy xong bộ dữ liệu mẫu ({cleaned_mode})",
        flash_message=(
            f"Staging={summary.staging_rows_loaded} dòng | "
            f"DQ Pass={summary.dq_result.overall_dq_pass_rate:.2f}% "
            f"({summary.dq_result.total_exceptions} lỗi bị chặn) | "
            f"Mass Balance={summary.prod_max_variance_kg:.3f} KG | "
            f"API Sync={synced_ok}/{synced_total} SUCCESS & đã cập nhật 14 BI Views."
        ),
    )


@router.post("/portal/recall", response_class=HTMLResponse)
def post_portal_recall(
    request: Request,
    batch_uid: str = Form(...),
    reason: str = Form(...),
) -> HTMLResponse:
    """Execute live UC-04 recall alert updating PostgreSQL & Public E-Label synchronously."""
    cleaned_uid = batch_uid.strip()
    cleaned_reason = reason.strip()
    if not cleaned_uid or not cleaned_reason:
        return _render_portal(
            request,
            status_code=400,
            flash_level="danger",
            flash_title="Thiếu thông tin thu hồi",
            flash_message="Vui lòng chọn mã lô FERT và nhập lý do cảnh báo thu hồi.",
        )

    with _PIPELINE_LOCK:
        from src.integration.mock_national_api import suspend_startup_bootstrap

        _ensure_elabels_hydrated()
        conn = get_db_connection()
        try:
            with suspend_startup_bootstrap(), TestClient(
                request.app, base_url=MOCK_BASE_URL
            ) as inproc_client:
                rec = trigger_recall_alert(
                    conn,
                    batch_uid=cleaned_uid,
                    recall_reason=cleaned_reason[:300],
                    base_url=MOCK_BASE_URL,
                    client=inproc_client,
                )
        except ValueError as exc:
            return _render_portal(
                request,
                status_code=400,
                flash_level="danger",
                flash_title="Không thể kích hoạt thu hồi",
                flash_message=str(exc),
            )
        finally:
            conn.close()

    elabel_url = f"/e-label/{rec.gtin_14}/{rec.batch_ai10}"
    if rec.http_status == 200:
        msg = (
            f"Đã bật trạng thái RECALLED cho lô {rec.batch_ai10} ({rec.gtin_14}) trên cả PostgreSQL "
            f"lẫn Nhãn điện tử công khai (HTTP 200 SUCCESS)."
        )
    elif rec.http_status == 409:
        msg = (
            f"Lô {rec.batch_ai10} ({rec.gtin_14}) đã ở trạng thái RECALLED trước đó "
            f"(Idempotency Guard HTTP 409 SKIPPED_409)."
        )
    else:
        msg = (
            f"Đã cập nhật PostgreSQL RECALLED cho lô {rec.batch_ai10}, "
            f"trạng thái API E-Label: HTTP {rec.http_status} ({rec.sync_outcome})."
        )

    return _render_portal(
        request,
        status_code=200,
        flash_level="danger",
        flash_title="Đã kích hoạt Cảnh báo Thu hồi Công khai (Khoản 7 Điều 52 NĐ 37/2026)",
        flash_message=msg,
        flash_elabel_url=elabel_url,
    )


# =============================================================================
# Public Consumer E-Label Routes (No Login Required — Decree 37 Art. 52 Cl. 6-7)
# =============================================================================


@router.get("/e-label", response_class=HTMLResponse)
def get_elabel_catalog(request: Request) -> HTMLResponse:
    """Public grid of all 6 FERT Consumer E-Labels with dynamic inline SVG QR codes."""
    from src.integration.mock_national_api import state

    _ensure_elabels_hydrated()
    base_origin = _resolve_public_base_url(request)
    labels = sorted(state.e_labels.values(), key=lambda lbl: lbl.batch_ai10)
    items = [
        {
            "label": lbl,
            "qr_url": f"{base_origin}/e-label/{lbl.gtin_14}/{lbl.batch_ai10}",
            "qr_svg": _make_qr_svg(f"{base_origin}/e-label/{lbl.gtin_14}/{lbl.batch_ai10}"),
        }
        for lbl in labels
    ]
    return templates.TemplateResponse(
        request=request,
        name="elabel_index.html",
        context={"active_nav": "elabel", "items": items},
        status_code=200,
    )


@router.get("/e-label/{gtin_14}/{batch_ai10}", response_class=HTMLResponse)
def get_elabel_detail(request: Request, gtin_14: str, batch_ai10: str) -> HTMLResponse:
    """Mobile-first Public Consumer E-Label (strictly 7 public fields — 0 B2B/commercial data)."""
    from src.integration.mock_national_api import state

    _ensure_elabels_hydrated()
    key = (gtin_14.strip(), batch_ai10.strip())
    label = state.e_labels.get(key)
    if label is None:
        return HTMLResponse(
            content=(
                "<html><body style='font-family:Segoe UI,sans-serif;padding:2rem;'>"
                "<h2>404 — Không tìm thấy Nhãn điện tử</h2>"
                f"<p>Không tồn tại nhãn công khai cho GTIN <code>{key[0]}</code> và lô <code>{key[1]}</code>.</p>"
                "<p><a href='/e-label'>&larr; Quay lại danh mục Nhãn điện tử</a></p>"
                "</body></html>"
            ),
            status_code=404,
        )

    base_origin = _resolve_public_base_url(request)
    qr_url = f"{base_origin}/e-label/{label.gtin_14}/{label.batch_ai10}"
    qr_svg = _make_qr_svg(qr_url)
    return templates.TemplateResponse(
        request=request,
        name="elabel_detail.html",
        context={
            "active_nav": "elabel",
            "label": label,
            "qr_url": qr_url,
            "qr_svg": qr_svg,
        },
        status_code=200,
    )


# =============================================================================
# Live GS1 Digital Link Resolver & Mock National TXNG Portal UI (Decree 372)
# =============================================================================


@router.get("/txng-portal", response_class=HTMLResponse)
def get_mock_txng_portal(request: Request) -> HTMLResponse:
    """Public catalog of published batches on Mock National TXNG Portal (no login)."""
    from src.integration.mock_national_api import state

    _ensure_elabels_hydrated()
    labels = sorted(state.e_labels.values(), key=lambda lbl: lbl.batch_ai10)
    items = [{"label": lbl} for lbl in labels]
    return templates.TemplateResponse(
        request=request,
        name="txng_portal.html",
        context={"active_nav": "txng", "items": items},
        status_code=200,
    )


@router.get("/01/{gtin_14}/10/{batch_ai10}", response_class=HTMLResponse)
def resolve_gs1_digital_link(
    request: Request,
    gtin_14: str,
    batch_ai10: str,
) -> HTMLResponse:
    """Live GS1 Digital Link Resolver (AI 01 + AI 10) for published public batches."""
    from src.integration.mock_national_api import state

    _ensure_elabels_hydrated()
    key = (gtin_14.strip(), batch_ai10.strip())
    label = state.e_labels.get(key)
    if label is None:
        return HTMLResponse(
            content=(
                "<html><body style='font-family:Segoe UI,sans-serif;padding:2rem;'>"
                "<h2>404 — Không tìm thấy hồ sơ GS1 Digital Link</h2>"
                f"<p>Không tồn tại hồ sơ công bố TXNG cho GTIN <code>{key[0]}</code> và lô <code>{key[1]}</code>.</p>"
                "<p><a href='/txng-portal'>&larr; Quay lại Cổng TXNG Quốc gia (Mock PoC)</a></p>"
                "</body></html>"
            ),
            status_code=404,
        )

    base_origin = _resolve_public_base_url(request)
    resolver_url = f"{base_origin}/01/{label.gtin_14}/10/{label.batch_ai10}"
    return templates.TemplateResponse(
        request=request,
        name="txng_resolver.html",
        context={
            "active_nav": "txng",
            "label": label,
            "resolver_url": resolver_url,
            "gtin_mod10_valid": is_valid_gtin(label.gtin_14),
            "batch_ai10_valid": is_valid_batch_ai10(label.batch_ai10),
        },
        status_code=200,
    )


# =============================================================================
# Read-Only AI Traceability Copilot API (SAP Joule Pattern — Exposed in /docs)
# =============================================================================


@copilot_router.post(
    "/api/v1/copilot/ask",
    response_model=CopilotAskResponse,
    summary="Hỏi AI Traceability Copilot (Read-Only SQL Tools — 0 DB Write, 0 Commercial Price)",
)
def post_copilot_ask(request: Request, payload: CopilotAskRequest) -> CopilotAskResponse:
    """Grounded Read-Only AI Copilot endpoint backed by PostgreSQL read-only views."""
    return ask_traceability_copilot(payload.question, client_ip=_extract_client_ip(request))
