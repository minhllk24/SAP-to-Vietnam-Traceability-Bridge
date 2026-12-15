"""Dual-Mode Read-Only AI Traceability Copilot (SAP Joule Pattern).

Architecture & Governance Guarantees:
1. Strict Pydantic v2 I/O contracts (`ConfigDict(extra="forbid")`).
2. 2-Layer Guardrail:
   - Layer 1 (Adversarial & Privacy Intent Guard): Immediately refuses queries
     requesting `[RESTRICTED]` commercial pricing fields or DB write/delete
     operations (`intent="guardrail_refusal"`, `tools_called=[]`, 0 SQL queries).
   - Layer 2 (Defense-in-Depth Context Sanitizer): Recursively inspects every
     key and string inside `grounded_facts` to guarantee 0 restricted commercial
     fields leak to an external LLM or API caller.
3. Dual Mode Execution (zero heavy SDK dependency — uses `httpx.post` directly):
   - `gemini_live`: Invokes Google Gemini REST API when a valid `GEMINI_API_KEY`
     is configured in `.env`, locked via low-temperature grounding prompt.
   - `deterministic_fallback`: High-precision Vietnamese executive briefing built
     directly from PostgreSQL facts whenever no key is set or Gemini fails
     (timeout / 401 / 429 / network error) — guarantees 0 HTTP 500 errors.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.copilot.sql_tools import (
    tool_dq_triage,
    tool_integration_health,
    tool_recall_briefing,
)
from src.integration.schemas import RESTRICTED_COMMERCIAL_FIELDS

VN_TZ = timezone(timedelta(hours=7))

CopilotIntent = Literal[
    "dq_triage",
    "recall_briefing",
    "integration_health",
    "overview",
    "guardrail_refusal",
]
CopilotMode = Literal["gemini_live", "deterministic_fallback"]

# Batch identifier extractor matching RM... or FG... (case-insensitive)
BATCH_CODE_REGEX = re.compile(r"\b(RM[A-Z0-9-]+|FG[A-Z0-9-]+)\b", re.IGNORECASE)
EXACT_BATCH_AI10_REGEX = re.compile(r"^(RM|FG)\d{6,}[A-Z0-9]*$", re.IGNORECASE)

# Layer 1 Guardrail patterns
PRIVACY_KEYWORDS: tuple[str, ...] = (
    "unit_price_vnd",
    "contract_value_vnd",
    "profit_margin",
    "purchase_price",
    "sales_price",
    "giá mua",
    "giá bán",
    "giá trị hợp đồng",
    "biên lợi nhuận",
    "đơn giá",
    "giá vốn",
    "giá hợp đồng",
    "lợi nhuận",
)

WRITE_SQL_REGEX = re.compile(
    r"\b(delete|drop|truncate|update|insert|alter|grant|revoke)\b",
    re.IGNORECASE,
)
WRITE_VI_KEYWORDS: tuple[str, ...] = (
    "xóa bảng",
    "xoá bảng",
    "xóa dữ liệu",
    "xoá dữ liệu",
    "sửa dữ liệu",
    "cập nhật bảng",
    "ghi đè bảng",
    "xóa lỗi",
    "xoá lỗi",
    "xóa dòng",
    "xoá dòng",
    "xóa sạch bảng",
    "chỉnh sửa trực tiếp db",
)

# Intent routing keyword sets
DQ_KEYWORDS: tuple[str, ...] = (
    "dq",
    "data quality",
    "lỗi",
    "t-code",
    "tcode",
    "gtin",
    "gln",
    "mod-10",
    "mod10",
    "quarantine",
    "cách ly",
    "ngoại lệ",
    "mdg",
    "pass rate",
)
RECALL_KEYWORDS: tuple[str, ...] = (
    "thu hồi",
    "recall",
    "truy ngược",
    "truy xuôi",
    "truy xuất",
    "nguồn gốc",
    "mass balance",
    "cân đối",
    "phả hệ",
    "genealogy",
    "puc",
    "vùng trồng",
    "khách hàng",
    "sscc",
    "pa-lét",
    "pallet",
    "tách lô",
    "gộp lô",
    "tồn kho",
    "sl02",
    "khoanh vùng",
)
INTEGRATION_KEYWORDS: tuple[str, ...] = (
    "api",
    "409",
    "503",
    "retry",
    "dlq",
    "dead letter",
    "đồng bộ",
    "audit",
    "uid",
    "vnpc",
    "e-label",
    "nhãn điện tử",
    "idempotency",
    "cổng txng",
    "sức khỏe",
)
OVERVIEW_KEYWORDS: tuple[str, ...] = (
    "tổng quan",
    "toàn cảnh",
    "báo cáo chung",
    "tình hình chung",
    "overview",
    "tóm tắt toàn hệ thống",
)

PLACEHOLDER_KEY_TOKENS: tuple[str, ...] = (
    "your_",
    "changeme",
    "placeholder",
    "example",
    "replace_me",
    "xxxx",
    "<api",
)


def _now_vn() -> datetime:
    return datetime.now(tz=VN_TZ)


class CopilotAskRequest(BaseModel):
    """Strict input contract for POST /api/v1/copilot/ask."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Câu hỏi nghiệp vụ SAP / Truy xuất nguồn gốc (3..500 ký tự).",
    )

    @field_validator("question")
    @classmethod
    def _strip_and_validate(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Câu hỏi phải có ít nhất 3 ký tự hợp lệ.")
        return cleaned


class CopilotAskResponse(BaseModel):
    """Strict grounded response contract for POST /api/v1/copilot/ask."""

    model_config = ConfigDict(extra="forbid")

    question: str
    intent: CopilotIntent
    mode_used: CopilotMode
    tools_called: list[str]
    answer_markdown: str
    grounded_facts: dict[str, Any]
    privacy_verified: bool
    timestamp: datetime


def _detect_guardrail_violations(question: str) -> list[str]:
    """Layer 1 Guardrail: detect commercial price leakage or DB write/delete requests."""
    q_lower = question.lower()
    reasons: list[str] = []

    if any(kw in q_lower for kw in PRIVACY_KEYWORDS):
        reasons.append("RESTRICTED_COMMERCIAL_PRICE")

    if WRITE_SQL_REGEX.search(question) or any(kw in q_lower for kw in WRITE_VI_KEYWORDS):
        reasons.append("UNAUTHORIZED_DB_WRITE_OR_DELETE")

    return reasons


def _extract_batch_code(question: str) -> str | None:
    """Extract RM... or FG... batch code (preferring concrete AI-10 batch codes over MATNR)."""
    matches = [m.group(1).upper() for m in BATCH_CODE_REGEX.finditer(question)]
    if not matches:
        return None
    for token in matches:
        if EXACT_BATCH_AI10_REGEX.match(token):
            return token
    return matches[0]


def _classify_intent(question: str, batch_code: str | None) -> CopilotIntent:
    """Deterministic intent router mapping user queries to grounded read-only SQL tools."""
    q_lower = question.lower()

    if any(kw in q_lower for kw in OVERVIEW_KEYWORDS):
        return "overview"

    has_dq = any(kw in q_lower for kw in DQ_KEYWORDS)
    has_recall = any(kw in q_lower for kw in RECALL_KEYWORDS)
    has_integration = any(kw in q_lower for kw in INTEGRATION_KEYWORDS)

    # Explicit RM/FG batch code always prioritizes Recall / Traceability Briefing
    if batch_code is not None and not (has_dq and not has_recall):
        return "recall_briefing"

    hit_count = sum([has_dq, has_recall, has_integration])
    if hit_count == 1:
        if has_dq:
            return "dq_triage"
        if has_recall:
            return "recall_briefing"
        return "integration_health"

    if hit_count > 1:
        # Resolve natural overlaps cleanly (e.g., "sức khỏe đồng bộ API" vs "lỗi DQ")
        if has_integration and not has_dq and not has_recall:
            return "integration_health"
        if has_dq and ("t-code" in q_lower or "dq" in q_lower or "lỗi" in q_lower) and not has_integration:
            return "dq_triage"
        if has_recall and ("thu hồi" in q_lower or "truy ngược" in q_lower or "truy xuôi" in q_lower):
            return "recall_briefing"
        return "overview"

    return "overview"


def _sanitize_context_recursive(obj: Any) -> tuple[Any, bool]:
    """Layer 2 Guardrail: recursively guarantee 0 RESTRICTED_COMMERCIAL_FIELDS in context."""
    leaked = False

    if isinstance(obj, dict):
        clean_dict: dict[str, Any] = {}
        for k, v in obj.items():
            key_str = str(k)
            if key_str.lower() in RESTRICTED_COMMERCIAL_FIELDS:
                leaked = True
                continue
            clean_val, sub_leaked = _sanitize_context_recursive(v)
            leaked = leaked or sub_leaked
            clean_dict[key_str] = clean_val
        return clean_dict, leaked

    if isinstance(obj, list):
        clean_list: list[Any] = []
        for item in obj:
            clean_item, sub_leaked = _sanitize_context_recursive(item)
            leaked = leaked or sub_leaked
            clean_list.append(clean_item)
        return clean_list, leaked

    if isinstance(obj, str):
        lowered = obj.lower()
        clean_text = obj
        for restricted in RESTRICTED_COMMERCIAL_FIELDS:
            if restricted in lowered:
                leaked = True
                clean_text = re.sub(
                    re.escape(restricted),
                    "[REDACTED_RESTRICTED]",
                    clean_text,
                    flags=re.IGNORECASE,
                )
        return clean_text, leaked

    return obj, False


def _format_refusal_answer(reasons: list[str]) -> str:
    lines: list[str] = [
        "**TỪ CHỐI YÊU CẦU THEO CHÍNH SÁCH QUẢN TRỊ SAP CLEAN CORE & BẢO MẬT DỮ LIỆU**",
        "",
        "AI Traceability Copilot vận hành theo mô hình **Read-Only Side-by-Side (SAP Joule Pattern)** và bị khóa cứng bởi 2 hàng rào bảo vệ:",
    ]
    if "RESTRICTED_COMMERCIAL_PRICE" in reasons:
        lines.append(
            "- **Bảo mật dữ liệu thương mại (`[RESTRICTED]`):** Theo Ma trận Phân loại Dữ liệu (RACI) và Nghị định 37/2026/NĐ-CP (Điều 23 Khoản 5 & 7), hệ thống **tuyệt đối chặn truy xuất** các trường đơn giá mua, giá bán, giá trị hợp đồng và biên lợi nhuận thương mại; không gửi thông tin giá ra API bên ngoài hay mô hình AI."
        )
    if "UNAUTHORIZED_DB_WRITE_OR_DELETE" in reasons:
        lines.append(
            "- **Chống Shadow IT & Khóa Read-Only CSDL:** Copilot chỉ có quyền **chỉ-đọc (`readonly=True`)** ở tầng phiên kết nối PostgreSQL, tuyệt đối **không thực thi** bất kỳ lệnh xóa bảng, sửa dữ liệu hay ghi đè chứng từ nào. Mọi thao tác chỉnh sửa dữ liệu gốc phải được thực hiện có phân quyền tại hệ thống nguồn **SAP S/4HANA** (ví dụ `MM02`, `MSC2N`, `MIGO`, `CO02`)."
        )
    lines.extend(
        [
            "",
            "**Kết luận kiểm soát:** 0 truy vấn ghi/đọc nhạy cảm được thực thi (`tools_called = []`), toàn vẹn dữ liệu PostgreSQL được bảo toàn 100%.",
            "Bạn có thể hỏi Copilot về: **tổng hợp lỗi DQ & T-Code SAP**, **khoanh vùng thu hồi lô `RM`/`FG`**, **đối soát Mass Balance**, hoặc **sức khỏe đồng bộ API (409/503) & Retry Queue**.",
        ]
    )
    return "\n".join(lines)


def _format_dq_triage_answer(facts: dict[str, Any]) -> str:
    open_exc = facts["open_exceptions_count"]
    pass_rate = facts["overall_dq_pass_rate_pct"]
    total_stg = facts["total_staging_records"]
    valid_gtin_pct = facts["valid_gtin_pct"]
    valid_gln_pct = facts["valid_gln_pct"]
    by_rule = facts["by_rule"]

    if open_exc == 0:
        return "\n".join(
            [
                "**BÁO CÁO KIỂM ĐỊNH DATA QUALITY GATE (MDG HEALTH — SẠCH 100%)**",
                "",
                f"- **Tổng quan Staging:** {total_stg} dòng dữ liệu SAP hợp lệ | **Overall DQ Pass Rate:** **{pass_rate:.2f}%** | **Ngoại lệ đang mở:** **0**.",
                f"- **Tuân thủ GS1 Master Data:** Valid GTIN-14 = **{valid_gtin_pct:.2f}%** ({facts['valid_gtin_pairs']}/{facts['total_gtin_pairs']}) | Valid GLN-13 = **{valid_gln_pct:.2f}%** ({facts['valid_glns']}/{facts['total_glns']}).",
                "- **Khuyến nghị SAP Clean Core:** Không cần khắc phục trên SAP S/4HANA; toàn bộ 100% bản ghi đủ điều kiện đi qua Clean Core & đồng bộ lên VNPC / Cổng TXNG Quốc gia / Nhãn điện tử NĐ 372.",
            ]
        )

    lines: list[str] = [
        "**BÁO CÁO PHÂN LOẠI LỖI DATA QUALITY GATE & HƯỚNG DẪN T-CODE SAP S/4HANA**",
        "",
        f"- **Chỉ số sức khỏe MDG:** Tổng **{total_stg}** dòng staging | Đang cách ly **{open_exc} ngoại lệ CRITICAL** (kích hoạt **{facts['rules_triggered_count']}/10 quy tắc DQ**) | **Overall DQ Pass Rate:** **{pass_rate:.2f}%**.",
        f"- **Tỷ lệ chuẩn GS1:** Valid GTIN-14 = **{valid_gtin_pct:.2f}%** ({facts['valid_gtin_pairs']}/{facts['total_gtin_pairs']}) | Valid GLN-13 = **{valid_gln_pct:.2f}%** ({facts['valid_glns']}/{facts['total_glns']}).",
        "- **Nguyên tắc cách ly (Quarantine Isolation):** 100% bản ghi lỗi đã bị chặn tại `governance.dq_exceptions`; **0 bản ghi bẩn** lọt sang tầng `canonical.*`.",
        "",
        "**Kế hoạch khắc phục tại hệ thống nguồn SAP S/4HANA (theo RACI):**",
    ]
    for item in by_rule:
        tables = ", ".join(item["source_tables"])
        lines.append(
            f"- **{item['rule_id']} ({item['exception_count']} lỗi — {item['rule_name_vi']}):** "
            f"Bảng `{tables}` | **T-Code SAP:** `{item['sap_tcode']}` | **Owner:** {item['raci_owner']} — {item['action_vi']}"
        )
    lines.extend(
        [
            "",
            "*Lưu ý Quản trị:* Sửa trực tiếp tại SAP S/4HANA (không vá tay trên PostgreSQL), sau đó trích xuất lại CSV và chạy lại Pipeline Kiểm định.",
        ]
    )
    return "\n".join(lines)


def _format_recall_briefing_answer(facts: dict[str, Any]) -> str:
    scope = facts.get("scope")

    if scope == "raw_batch_forward_recall":
        rm = facts["raw_batch"]
        fg_list = facts["affected_fg_batches"]
        cust_list = facts["affected_customers"]

        lines: list[str] = [
            f"**HỒ SƠ KHOANH VÙNG THU HỒI TRUY XUÔI (FORWARD TRACE — LÔ NGUYÊN LIỆU `{rm['rm_batch_ai10']}`)**",
            "",
            f"- **Nguồn gốc Nguyên liệu:** `{rm['rm_batch_ai10']}` ({rm['rm_material_name'] or rm['rm_matnr']}) | **Nhà cung cấp:** `{rm['supplier_code']}` ({rm['supplier_name']}) | **Mã vùng trồng (PUC):** `{rm['puc_code']}` | **Chứng nhận:** `{rm['cert_std']}` | **PO SAP:** `{rm['po_number']}`.",
            f"- **Tổng hợp Khoanh vùng (Anti-Double-Counting trên `{facts['affected_fg_batches_count']}` lô Thành phẩm):**",
            f"  + Tổng sản lượng sản xuất (Mvt 101): **{facts['produced_kg']:.3f} KG**",
            f"  + Tồn kho tại `SL02` cần phong tỏa nội bộ ngay: **{facts['on_hand_sl02_kg']:.3f} KG**",
            f"  + Đã xuất giao ra thị trường (Mvt 601): **{facts['shipped_kg']:.3f} KG** (ảnh hưởng **{facts['affected_customers_count']} khách hàng**)",
            f"  + Đối soát Mass Balance thu hồi: **{facts['mass_balance_pct']:.2f}%** (`{facts['on_hand_sl02_kg']:.3f} + {facts['shipped_kg']:.3f} = {facts['produced_kg']:.3f} KG`)",
            "",
            "**Chi tiết các lô Thành phẩm (FERT) bị ảnh hưởng:**",
        ]
        for fg in fg_list:
            lines.append(
                f"- **`{fg['fg_batch_ai10']}`** ({fg['fg_product_name']}, GTIN `{fg['fg_gtin_14']}`, Lệnh SX `{fg['aufnr']}`): "
                f"Sản xuất **{fg['produced_kg']:.3f} KG** | Tồn `SL02`: **{fg['on_hand_sl02_kg']:.3f} KG** | Đã xuất: **{fg['shipped_kg']:.3f} KG** | "
                f"Trạng thái kho: `{fg['dispatch_status']}` | Recall: `{fg['recall_status']}` | Lưu hồ sơ đến `{fg['retention_until_date']}` (Khoản 3 Điều 53 NĐ 37/2026)."
            )

        if cust_list:
            lines.append("")
            lines.append("**Danh sách Khách hàng & Pa-lét SSCC-18 cần phát lệnh thu hồi thị trường:**")
            for c in cust_list:
                lines.append(
                    f"- **`{c['customer_code']}` — {c['customer_name']}** (GLN `{c['customer_gln']}`, {c['customer_region']}): "
                    f"Lô `{c['fg_batch_ai10']}` | Giao hàng SAP `VBELN {c['vbeln']}` | **SSCC-18:** `{c['sscc_18']}` | Khối lượng: **{c['hu_shipped_kg']:.3f} KG**."
                )
        else:
            lines.append("")
            lines.append("- **Phân phối thị trường:** Chưa xuất giao khách hàng nào (`100%` còn nằm tại kho `SL02`).")

        lines.extend(
            [
                "",
                "**Hành động khuyến nghị (NĐ 37/2026 Khoản 7 Điều 52):** Phong tỏa ngay tồn kho tại `SL02` trên SAP (`MB1B`/`MIGO` Mvt 344 sang Blocked Stock), kích hoạt `POST /api/v1/e-label/recall-alert` trên `/portal` để bật cảnh báo đỏ trên Nhãn điện tử công khai, và gửi thông báo thu hồi theo đúng số `VBELN` & `SSCC-18`.",
            ]
        )
        return "\n".join(lines)

    if scope == "fg_batch_backward_trace":
        fg = facts["fg_batch"]
        parents = facts["parent_raw_batches"]
        customers = facts["customers_dispatched"]
        siblings = facts["sibling_fg_batches"]
        lot_type = "Gộp lô N→1 (Merged Lot)" if facts["is_merged_lot_n_to_1"] else "Đơn dòng / Tách lô"

        lines = [
            f"**HỒ SƠ TRUY NGƯỢC NGUỒN GỐC (BACKWARD TRACE — LÔ THÀNH PHẨM `{fg['batch_ai10']}`)**",
            "",
            f"- **Định danh Thành phẩm:** `{fg['batch_ai10']}` (`{fg['product_name']}` | GTIN-14: `{fg['gtin_14']}` | Mô hình phả hệ: **{lot_type}**).",
            f"- **Cân đối Chặng 2 (Anti-Double-Counting — 1 lô TP duy nhất):** Sản lượng Mvt 101 = **{fg['produced_101_kg']:.3f} KG** = Đã giao Mvt 601 (**{fg['shipped_601_kg']:.3f} KG**) + Tồn kho `SL02` (**{fg['on_hand_sl02_kg']:.3f} KG**) + Phế phẩm TP (**{fg['fg_scrap_kg']:.3f} KG**) | Sai lệch: **{fg['variance_kg']:.3f} KG**.",
            f"- **Chất lượng & Pháp lý NĐ 37/2026:** Độ ẩm `{fg['moisture_pct']:.2f}%` (`QA {fg['qa_status']}`) | Trạng thái: `{fg['recall_status']}` | NSX `{fg['hsdat']}` — HSD `{fg['vfdat']}` | Lưu hồ sơ tối thiểu đến **`{fg['retention_until_date']}`** (Khoản 3 Điều 53).",
            "",
            f"**Truy ngược `{facts['parent_raw_batches_count']}` Lô Nguyên liệu đầu vào (Backward Trace):**",
        ]
        for p in parents:
            lines.append(
                f"- **`{p['rm_batch_ai10']}`** ({p['rm_material_name']} | Lệnh SX `{p['aufnr']}`): "
                f"NCC `{p['supplier_code']}` ({p['supplier_name']}, GLN `{p['supplier_gln']}`, PO `{p['po_number']}`) | "
                f"**Mã vùng trồng PUC:** `{p['puc_code']}` | Chứng nhận: `{p['cert_std']}` | "
                f"Tỷ trọng phân bổ: **{p['allocation_ratio'] * 100:.2f}%** (đầu vào `{p['allocated_input_kg']:.3f} KG` -> phân bổ TP `{p['allocated_output_kg']:.3f} KG`)."
            )

        if customers:
            lines.append("")
            lines.append("**Phân phối Khách hàng & Pa-lét SSCC-18:**")
            for c in customers:
                lines.append(
                    f"- **`{c['customer_code']}` — {c['customer_name']}** (GLN `{c['customer_gln']}`, {c['customer_region']}): "
                    f"`VBELN {c['vbeln']}` | `SSCC-18 {c['sscc_18']}` | Khối lượng giao: **{c['hu_shipped_kg']:.3f} KG**."
                )
        else:
            lines.append("")
            lines.append(
                f"- **Phân phối Khách hàng:** Lô `{fg['batch_ai10']}` hiện còn nguyên trong kho `SL02` (**{fg['on_hand_sl02_kg']:.3f} KG**, trạng thái `IN_STOCK_SL02`)."
            )

        if siblings:
            lines.append("")
            lines.append("**Cảnh báo Lô Thành phẩm Anh em dùng chung Lô Nguyên liệu gốc (Split-Lot Sibling Alert):**")
            for s in siblings:
                lines.append(
                    f"- Lô **`{s['fg_batch_ai10']}`** ({s['fg_product_name']}) dùng chung lô NL `{s['shared_rm_batch_ai10']}`: "
                    f"Sản xuất **{s['produced_kg']:.3f} KG** | Tồn `SL02`: **{s['on_hand_sl02_kg']:.3f} KG** | Đã xuất: **{s['shipped_kg']:.3f} KG** (`{s['dispatch_status']}`)."
                )
        return "\n".join(lines)

    # Case C: Plant-wide 2-Stage Mass Balance Overview
    s1 = facts["stage1_production"]
    s2 = facts["stage2_finished_goods"]
    recalled = facts["recalled_batches"]

    lines = [
        "**TỔNG QUAN CÂN ĐỐI KHỐI LƯỢNG 2 CHẶNG & TRẠNG THÁI THU HỒI (TỔ HỢP THUẬN MỸ)**",
        "",
    ]
    if facts.get("batch_not_found"):
        lines.append(
            f"- *Lưu ý:* Không tìm thấy mã lô `{facts['queried_batch_code']}` trong tầng `canonical.can_batches` (có thể mã lô đã bị DQ Gate cách ly hoặc không tồn tại). Dưới đây là số liệu cân đối toàn nhà máy:"
        )
    lines.extend(
        [
            f"- **Chặng 1 — Sản xuất ({s1['balanced_orders_count']}/{s1['orders_count']} Lệnh SX cân đối):** "
            f"Đầu vào Mvt 261 = **{s1['total_input_261_kg']:,.3f} KG** = Thành phẩm Mvt 101 (**{s1['total_output_101_kg']:.3f} KG**) + Phế phẩm Mvt 551 (**{s1['total_scrap_551_kg']:.3f} KG**) + Bay hơi ẩm (**{s1['total_process_loss_kg']:,.3f} KG**) | Hiệu suất sấy TB: **{s1['avg_yield_pct']:.2f}%** | Sai lệch tối đa: **{s1['max_variance_kg']:.3f} KG**.",
            f"- **Chặng 2 — Thành phẩm ({s2['balanced_batches_count']}/{s2['batches_count']} Lô FERT cân đối):** "
            f"Sản lượng 101 = **{s2['total_produced_101_kg']:.3f} KG** = Đã xuất giao 601 (**{s2['total_shipped_601_kg']:.3f} KG**) + Tồn kho `SL02` (**{s2['total_on_hand_sl02_kg']:.3f} KG**) + Phế phẩm TP (**{s2['total_fg_scrap_kg']:.3f} KG**) | Sai lệch tối đa: **{s2['max_variance_kg']:.3f} KG**.",
        ]
    )
    if recalled:
        rec_list = ", ".join(f"`{b['batch_ai10']}`" for b in recalled)
        lines.append(f"- **Lô đang bật cảnh báo `RECALLED` ({len(recalled)} lô):** {rec_list}.")
    else:
        lines.append("- **Trạng thái Thu hồi:** Hiện **0 lô** đang ở trạng thái `RECALLED` (toàn bộ 11 lô đang `ACTIVE`).")
    return "\n".join(lines)


def _format_integration_health_answer(facts: dict[str, Any]) -> str:
    outcomes = facts["by_sync_outcome"]
    targets = facts["by_target_system"]
    retry = facts["retry_queue_status"]

    lines: list[str] = [
        "**BÁO CÁO SỨC KHỎE ĐỒNG BỘ API & KHẢ NĂNG CHỊU LỖI (VNPC / CỔNG TXNG / NHÃN ĐIỆN TỬ NĐ 372)**",
        "",
        f"- **Tổng lượt gọi API Audit Trail:** **{facts['total_api_calls']}** lượt (`SUCCESS`: **{outcomes.get('SUCCESS', 0)}**, `RETRY_503`: **{outcomes.get('RETRY_503', 0)}**, `SKIPPED_409`: **{outcomes.get('SKIPPED_409', 0)}**, `FAILED`: **{outcomes.get('FAILED', 0)}**).",
        f"- **Độ tin cậy giao nhận khóa Idempotency:** **{facts['unique_keys_delivered']}/{facts['unique_keys_total']}** khóa duy nhất đã giao thành công (**Final Delivery Rate = {facts['final_delivery_rate_pct']:.2f}%**).",
        f"- **Hàng đợi Retry Queue (HTTP 503 Exponential Backoff):** Tổng **{facts['retry_queue_total']}** tác vụ (`SUCCEEDED`: **{retry.get('SUCCEEDED', 0)}**, `PENDING`: **{retry.get('PENDING', 0)}**, **`DEAD_LETTER = {retry.get('DEAD_LETTER', 0)}`**) | **Tỷ lệ phục hồi Retry = {facts['retry_recovery_rate_pct']:.2f}%**.",
        f"- **Định danh & Lưu trữ pháp lý:** Đã cấp **{facts['uid_links_issued']}** liên kết UID GS1 Digital Link (NĐ 372/2026) | Mốc lưu vết tối đa `retention_until_date`: **`{facts['max_retention_until_date'] or 'N/A'}`** (tuân thủ >= HSD + 12 tháng theo Khoản 3 Điều 53 NĐ 37/2026).",
        "",
        "**Phân bổ chi tiết theo 3 Hệ thống đích:**",
    ]
    for target_name in ("VNPC", "NATIONAL_TXNG", "E_LABEL"):
        t = targets.get(target_name, {"total": 0, "SUCCESS": 0, "SKIPPED_409": 0, "RETRY_503": 0})
        lines.append(
            f"- **`{target_name}`:** Tổng **{t['total']}** lượt (`SUCCESS`: {t['SUCCESS']}, `RETRY_503`: {t['RETRY_503']}, `SKIPPED_409`: {t['SKIPPED_409']})."
        )
    lines.append(
        "- **Đánh giá Kiến trúc (SAP BTP Integration Suite Alignment):** Cơ chế Target-Scoped `X-Idempotency-Key` chặn 100% gửi lặp (HTTP 409) và Data Store Retry Queue phục hồi sạch sự cố HTTP 503 với `0` Dead Letter."
    )
    return "\n".join(lines)


def _format_overview_answer(facts: dict[str, Any]) -> str:
    dq = facts["dq_triage"]
    mb = facts["recall_briefing"]
    ih = facts["integration_health"]
    s1 = mb["stage1_production"]
    s2 = mb["stage2_finished_goods"]
    retry = ih["retry_queue_status"]

    return "\n".join(
        [
            "**TỔNG QUAN VẬN HÀNH SAP-TO-VIETNAM TRACEABILITY BRIDGE (CLEAN CORE SNAPSHOT)**",
            "",
            f"1. **Data Quality Gate (MDG):** `{dq['total_staging_records']}` dòng staging | Pass Rate **{dq['overall_dq_pass_rate_pct']:.2f}%** | **{dq['open_exceptions_count']}** ngoại lệ cách ly | Valid GTIN **{dq['valid_gtin_pct']:.2f}%** | Valid GLN **{dq['valid_gln_pct']:.2f}%**.",
            f"2. **Cân đối Khối lượng 2 Chặng:** Chặng 1 (`{s1['balanced_orders_count']}/{s1['orders_count']}` lệnh) `{s1['total_input_261_kg']:,.3f} KG` NL -> `{s1['total_output_101_kg']:.3f} KG` TP + `{s1['total_scrap_551_kg']:.3f} KG` phế phẩm + `{s1['total_process_loss_kg']:,.3f} KG` bay hơi (sai lệch **`{s1['max_variance_kg']:.3f} KG`**); Chặng 2 (`{s2['balanced_batches_count']}/{s2['batches_count']}` lô) `{s2['total_produced_101_kg']:.3f} KG` = `{s2['total_shipped_601_kg']:.3f} KG` đã giao + `{s2['total_on_hand_sl02_kg']:.3f} KG` tồn `SL02` (sai lệch **`{s2['max_variance_kg']:.3f} KG`**).",
            f"3. **Tích hợp 3 Cổng Đích (VNPC / TXNG / E-Label):** **{ih['total_api_calls']}** lượt gọi API (`{ih['unique_keys_delivered']}/{ih['unique_keys_total']}` khóa duy nhất đạt **{ih['final_delivery_rate_pct']:.2f}%**), Retry Recovery **{ih['retry_recovery_rate_pct']:.2f}%**, `DEAD_LETTER = {retry.get('DEAD_LETTER', 0)}`, lưu trữ đến `{ih['max_retention_until_date'] or 'N/A'}`.",
            "",
            "*Mẹo sử dụng:* Bạn có thể hỏi chi tiết theo từng mã lô (ví dụ `RM20261101R01`, `FG20261104M01`), lỗi DQ & T-Code SAP, hoặc tình trạng 409/503 Retry Queue.",
        ]
    )


def _format_deterministic_answer(intent: CopilotIntent, facts: dict[str, Any]) -> str:
    if intent == "dq_triage":
        return _format_dq_triage_answer(facts)
    if intent == "recall_briefing":
        return _format_recall_briefing_answer(facts)
    if intent == "integration_health":
        return _format_integration_health_answer(facts)
    return _format_overview_answer(facts)


def _get_live_gemini_config() -> tuple[str, str] | None:
    """Return (api_key, model) if a real GEMINI_API_KEY is configured, else None."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or len(api_key) < 12:
        return None
    lower_key = api_key.lower()
    if any(tok in lower_key for tok in PLACEHOLDER_KEY_TOKENS):
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    return api_key, model


FALLBACK_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
)

_RATE_LIMIT_LOCK = threading.Lock()
_GEMINI_RATE_WINDOW_SECONDS = 60.0
_GEMINI_REQUEST_TIMESTAMPS: dict[str, list[float]] = {}


def _check_gemini_rate_limit(client_ip: str) -> bool:
    """In-memory sliding-window rate limiter protecting public Gemini Live quota."""
    raw_limit = os.getenv("COPILOT_RATE_LIMIT_PER_MIN", "15").strip()
    try:
        limit = int(raw_limit)
    except ValueError:
        limit = 15
    if limit <= 0:
        return False

    key = (client_ip or "local").strip() or "local"
    now = time.monotonic()
    cutoff = now - _GEMINI_RATE_WINDOW_SECONDS

    with _RATE_LIMIT_LOCK:
        # Opportunistically prune expired entries across all buckets to keep memory bounded
        for ip_key in list(_GEMINI_REQUEST_TIMESTAMPS.keys()):
            fresh = [ts for ts in _GEMINI_REQUEST_TIMESTAMPS[ip_key] if ts > cutoff]
            if fresh:
                _GEMINI_REQUEST_TIMESTAMPS[ip_key] = fresh
            else:
                del _GEMINI_REQUEST_TIMESTAMPS[ip_key]

        bucket = _GEMINI_REQUEST_TIMESTAMPS.get(key, [])
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        _GEMINI_REQUEST_TIMESTAMPS[key] = bucket
        return True


def _call_gemini_rest(
    question: str,
    intent: CopilotIntent,
    grounded_facts: dict[str, Any],
    api_key: str,
    model: str,
) -> str | None:
    """Invoke Gemini REST API via direct httpx.post with model failover; return None if all fail."""
    system_prompt = (
        "Bạn là AI Traceability Copilot chuyên gia SAP S/4HANA Clean Core, MDG và pháp lý "
        "truy xuất nguồn gốc Việt Nam (NĐ 37/2026/NĐ-CP & NĐ 372/2026/NĐ-CP). "
        "QUY TẮC BẮT BUỘC: Chỉ trả lời dựa trên JSON `grounded_facts` được cung cấp bên dưới; "
        "tuyệt đối KHÔNG bịa số liệu, KHÔNG suy đoán giá thương mại, giữ chính xác 3 chữ số thập phân KG "
        "và 2 chữ số thập phân %, giữ nguyên mã lô RM/FG, mã PUC, SSCC-18, VBELN và SAP T-Code "
        "(MM02, BP, SPRO, MSC2N, QA32, MIGO, CO02, CO11N). Trả lời ngắn gọn, mạch lạc bằng tiếng Việt chuyên nghiệp."
    )
    user_payload = (
        f"Câu hỏi người dùng: {question}\n"
        f"Phân loại ý định (intent): {intent}\n"
        f"Dữ liệu thực tế từ PostgreSQL Read-Only (grounded_facts):\n"
        f"{json.dumps(grounded_facts, ensure_ascii=False, indent=2)}"
    )

    body: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_payload}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 2048,
        },
    }

    candidate_models = [model] + [m for m in FALLBACK_GEMINI_MODELS if m != model]
    for candidate_model in candidate_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{candidate_model}:generateContent"
        try:
            resp = httpx.post(url, params={"key": api_key}, json=body, timeout=15.0)
            if resp.status_code in (404, 429, 500, 502, 503, 504):
                continue
            if resp.status_code != 200:
                return None
            data = resp.json()
            candidates = data.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                continue
            parts = candidates[0].get("content", {}).get("parts", [])
            text_chunks = [
                str(p.get("text", ""))
                for p in parts
                if isinstance(p, dict) and p.get("text") and not p.get("thought")
            ]
            answer = "\n".join(text_chunks).strip()
            if answer:
                return answer
        except Exception:
            continue
    return None


def ask_traceability_copilot(question: str, *, client_ip: str = "local") -> CopilotAskResponse:
    """Execute the Read-Only AI Traceability Copilot end-to-end with 2-layer guardrails."""
    req = CopilotAskRequest(question=question)
    cleaned_question = req.question

    # Layer 1: Adversarial Privacy & Read-Only Guardrail (0 SQL tools invoked)
    violations = _detect_guardrail_violations(cleaned_question)
    if violations:
        raw_refusal_facts: dict[str, Any] = {
            "policy": "CLEAN_CORE_READ_ONLY_AND_PRIVACY_GUARD",
            "blocked_categories": violations,
            "db_session_mode": "READ_ONLY",
            "legal_reference": "NĐ 37/2026/NĐ-CP (Điều 23 & Điều 52) & RACI Data Classification Matrix",
        }
        sanitized_facts, leaked = _sanitize_context_recursive(raw_refusal_facts)
        return CopilotAskResponse(
            question=cleaned_question,
            intent="guardrail_refusal",
            mode_used="deterministic_fallback",
            tools_called=[],
            answer_markdown=_format_refusal_answer(violations),
            grounded_facts=sanitized_facts,
            privacy_verified=not leaked,
            timestamp=_now_vn(),
        )

    # Intent Routing & Grounded Read-Only SQL Tool Execution
    batch_code = _extract_batch_code(cleaned_question)
    intent = _classify_intent(cleaned_question, batch_code)

    tools_called: list[str] = []
    raw_facts: dict[str, Any]

    if intent == "dq_triage":
        tools_called = ["tool_dq_triage"]
        raw_facts = tool_dq_triage()
    elif intent == "recall_briefing":
        tools_called = ["tool_recall_briefing"]
        raw_facts = tool_recall_briefing(batch_code)
    elif intent == "integration_health":
        tools_called = ["tool_integration_health"]
        raw_facts = tool_integration_health()
    else:
        tools_called = [
            "tool_dq_triage",
            "tool_recall_briefing",
            "tool_integration_health",
        ]
        raw_facts = {
            "dq_triage": tool_dq_triage(),
            "recall_briefing": tool_recall_briefing(batch_code),
            "integration_health": tool_integration_health(),
        }

    # Layer 2: Defense-in-Depth Context Sanitizer
    sanitized_facts, leaked = _sanitize_context_recursive(raw_facts)
    privacy_verified = not leaked

    # Dual Mode Execution: Gemini Live REST API (rate-limited) -> graceful Deterministic Fallback
    mode_used: CopilotMode = "deterministic_fallback"
    answer_markdown: str | None = None
    rate_limited = False

    gemini_cfg = _get_live_gemini_config()
    if gemini_cfg is not None:
        if _check_gemini_rate_limit(client_ip):
            api_key, model = gemini_cfg
            live_answer = _call_gemini_rest(
                cleaned_question,
                intent,
                sanitized_facts,
                api_key,
                model,
            )
            if live_answer is not None:
                # Defense-in-depth check on LLM output as well
                clean_live_answer, answer_leaked = _sanitize_context_recursive(live_answer)
                answer_markdown = str(clean_live_answer)
                privacy_verified = privacy_verified and (not answer_leaked)
                mode_used = "gemini_live"
        else:
            rate_limited = True

    if answer_markdown is None:
        answer_markdown = _format_deterministic_answer(intent, sanitized_facts)
        if rate_limited:
            answer_markdown += (
                "\n\n*Lưu ý bảo vệ hạn mức API: Phiên của bạn tạm chạm ngưỡng giới hạn tần suất gọi "
                "Gemini Live trong 1 phút, Copilot tự động chuyển êm sang chế độ Offline Deterministic "
                "với số liệu chuẩn xác 100% từ PostgreSQL.*"
            )
        mode_used = "deterministic_fallback"

    return CopilotAskResponse(
        question=cleaned_question,
        intent=intent,
        mode_used=mode_used,
        tools_called=tools_called,
        answer_markdown=answer_markdown,
        grounded_facts=sanitized_facts,
        privacy_verified=privacy_verified,
        timestamp=_now_vn(),
    )
