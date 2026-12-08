"""Shared Pydantic v2 Schemas for Mock National Platform API & Adapter Client.

Matches docs/phase5_integration/API_Contract.yaml (OpenAPI 3.0.3) 1:1.
Enforces:
- Strict Whitelist via ConfigDict(extra="forbid") blocking all [RESTRICTED]
  commercial fields and B2B leakage on Public Consumer views.
- GS1 Mod-10 & AI (10) validation reusing src.dq.gs1_utils.
- Decree 37/2026/ND-CP compliance:
  * Art. 23 Cl. 5 (Regulator / Portal View — 9 fields)
  * Art. 23 Cl. 7 (Public Consumer View — 7 fields incl. product_image_url & applied_standard)
  * Art. 52 Cl. 6 (No-login public access) & Cl. 7 (Public recall alert)
  * Art. 53 Cl. 3 (Minimum retention >= expiry_date + 12 months)
- Decree 372/2026/ND-CP GS1 Digital Link UID structure.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.dq.gs1_utils import (
    is_valid_batch_ai10,
    is_valid_gln13,
    is_valid_gtin,
    is_valid_sscc18,
)

# Privacy Hygiene Constants (shared across Adapter Client & Phase 7 pytest suite)
RESTRICTED_COMMERCIAL_FIELDS: frozenset[str] = frozenset(
    {
        "unit_price_vnd",
        "contract_value_vnd",
        "profit_margin",
        "purchase_price",
        "sales_price",
    }
)

PUBLIC_FORBIDDEN_FIELDS: frozenset[str] = RESTRICTED_COMMERCIAL_FIELDS | frozenset(
    {
        "customer_gln",
        "supplier_gln",
        "kunnr",
        "lifnr",
        "vbeln",
        "ebeln",
        "aufnr",
        "sscc_18",
    }
)

TargetSystem = Literal["VNPC", "NATIONAL_TXNG", "E_LABEL"]
CteType = Literal[
    "RECEIVING",
    "QA_OBSERVATION",
    "TRANSFORMATION",
    "PACKING_TRANSFER",
    "SHIPPING",
]
ItemRole = Literal["INPUT", "OUTPUT", "SCRAP", "PROCESS_LOSS", "MOVED", "SHIPPED"]
RecallStatus = Literal["ACTIVE", "RECALLED"]
QaStatus = Literal["PASSED", "FAILED", "PENDING"]
MaterialType = Literal["ROH", "FERT"]


def _add_12_months(d: date) -> date:
    """Add exact 12 calendar months matching PostgreSQL (d + INTERVAL '12 months')::DATE."""
    target_year = d.year + 1
    max_day = calendar.monthrange(target_year, d.month)[1]
    return date(target_year, d.month, min(d.day, max_day))


def _validate_gtin14_value(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) != 14 or not is_valid_gtin(cleaned):
        raise ValueError(f"gtin_14 must be a 14-digit Mod-10 valid GS1 GTIN, got: {value!r}")
    return cleaned


def _validate_gln13_value(value: str) -> str:
    cleaned = value.strip()
    if not is_valid_gln13(cleaned):
        raise ValueError(f"GLN must be a 13-digit Mod-10 valid GS1 GLN-13, got: {value!r}")
    return cleaned


def _validate_sscc18_value(value: str) -> str:
    cleaned = value.strip()
    if not is_valid_sscc18(cleaned):
        raise ValueError(f"sscc_18 must be an 18-digit Mod-10 valid GS1 SSCC-18, got: {value!r}")
    return cleaned


def _validate_batch_ai10_value(value: str) -> str:
    if not is_valid_batch_ai10(value):
        raise ValueError(
            f"batch_ai10 must conform to GS1 AI (10) (^[A-Za-z0-9-]{{1,20}}$), got: {value!r}"
        )
    return value


def _validate_http_url(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise ValueError(f"{field_label} must be a valid http(s) URL, got: {value!r}")
    return cleaned


class _StrictModel(BaseModel):
    """Base model enforcing strict Whitelist policy (extra='forbid')."""

    model_config = ConfigDict(extra="forbid")


# =============================================================================
# 1. VNPC (vnpc.gs1.gov.vn Mock)
# =============================================================================


class VnpcProductPayload(_StrictModel):
    """POST /api/v1/vnpc/products — Product Master registration (893 prefix)."""

    gtin_14: str
    product_name: str = Field(min_length=1, max_length=200)
    product_image_url: str = Field(min_length=10, max_length=500)
    pack_spec: str = Field(min_length=1, max_length=100)
    net_weight_kg: Decimal = Field(gt=Decimal("0"))
    producer_name: str = Field(min_length=1, max_length=200)
    producer_address: str = Field(min_length=1, max_length=300)
    producer_gln: str
    origin_province: str = Field(min_length=1, max_length=150)
    applied_standard: str = Field(min_length=1, max_length=200)
    cert_standard: str = Field(min_length=1, max_length=100)

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str) -> str:
        return _validate_gtin14_value(v)

    @field_validator("producer_gln")
    @classmethod
    def check_producer_gln(cls, v: str) -> str:
        return _validate_gln13_value(v)

    @field_validator("product_image_url")
    @classmethod
    def check_image_url(cls, v: str) -> str:
        return _validate_http_url(v, "product_image_url")


class VnpcProductResponse(_StrictModel):
    """201 Created response for VNPC product registration."""

    vnpc_registration_id: str
    gtin_14: str
    status: Literal["REGISTERED"] = "REGISTERED"
    registered_at: datetime

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str) -> str:
        return _validate_gtin14_value(v)


# =============================================================================
# 2. National TXNG Portal (Regulator / Portal View — 9 fields Art. 23 Cl. 5)
# =============================================================================


class CteEventItemPayload(_StrictModel):
    """Single Mass Balance SSOT line item within a CTE event."""

    item_role: ItemRole
    batch_uid: str | None = None
    gtin_14: str | None = None
    sscc_18: str | None = None
    qty_entry: Decimal = Field(gt=Decimal("0"))
    uom_entry: str = Field(min_length=1, max_length=10)
    qty_kg: Decimal = Field(gt=Decimal("0"))

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str | None) -> str | None:
        return _validate_gtin14_value(v) if v is not None else None

    @field_validator("sscc_18")
    @classmethod
    def check_sscc18(cls, v: str | None) -> str | None:
        return _validate_sscc18_value(v) if v is not None else None

    @model_validator(mode="after")
    def check_process_loss_batch_rule(self) -> CteEventItemPayload:
        if self.item_role == "PROCESS_LOSS" and self.batch_uid is not None:
            raise ValueError("batch_uid must be NULL when item_role is 'PROCESS_LOSS'.")
        if self.item_role != "PROCESS_LOSS" and not self.batch_uid:
            raise ValueError(f"batch_uid is mandatory when item_role is '{self.item_role}'.")
        return self


class GenealogyEdgePayload(_StrictModel):
    """Single N-N directed genealogy edge carrying linear mass balance allocation."""

    parent_batch_uid: str = Field(min_length=1, max_length=80)
    child_batch_uid: str = Field(min_length=1, max_length=80)
    aufnr: str = Field(min_length=1, max_length=20)
    allocation_ratio: Decimal = Field(gt=Decimal("0"), le=Decimal("1"))
    allocated_input_kg: Decimal = Field(ge=Decimal("0"))
    allocated_output_kg: Decimal = Field(ge=Decimal("0"))
    allocated_scrap_kg: Decimal = Field(ge=Decimal("0"))
    allocated_process_loss_kg: Decimal = Field(ge=Decimal("0"))

    @model_validator(mode="after")
    def check_no_self_loop(self) -> GenealogyEdgePayload:
        if self.parent_batch_uid == self.child_batch_uid:
            raise ValueError("parent_batch_uid and child_batch_uid must not be identical.")
        return self


class MassBalanceSummaryPayload(_StrictModel):
    """Order-level Mass Balance verification summary attached to TRANSFORMATION events."""

    input_261_kg: Decimal = Field(ge=Decimal("0"))
    output_101_kg: Decimal = Field(ge=Decimal("0"))
    scrap_551_kg: Decimal = Field(ge=Decimal("0"))
    process_loss_kg: Decimal = Field(ge=Decimal("0"))
    variance_kg: Decimal
    is_balanced: bool


class HandlingUnitPayload(_StrictModel):
    """SSCC-18 pallet logistics aggregation (permitted on Regulator View only)."""

    sscc_18: str
    carton_gtin_14: str
    batch_uid: str = Field(min_length=1, max_length=80)
    vbeln: str = Field(min_length=1, max_length=20)
    customer_gln: str
    carton_qty: Decimal = Field(gt=Decimal("0"))
    net_weight_kg: Decimal = Field(gt=Decimal("0"))

    @field_validator("sscc_18")
    @classmethod
    def check_sscc18(cls, v: str) -> str:
        return _validate_sscc18_value(v)

    @field_validator("carton_gtin_14")
    @classmethod
    def check_carton_gtin14(cls, v: str) -> str:
        return _validate_gtin14_value(v)

    @field_validator("customer_gln")
    @classmethod
    def check_customer_gln(cls, v: str) -> str:
        return _validate_gln13_value(v)


class RegulatorCteEventPayload(_StrictModel):
    """POST /api/v1/national-txng/cte-events — 9-field Regulator/Portal CTE payload."""

    event_id: str = Field(min_length=1, max_length=64)
    cte_type: CteType
    event_ts: datetime
    location_gln: str
    partner_gln: str | None = None
    sap_doc_type: str = Field(min_length=1, max_length=20)
    sap_doc_ref: str = Field(min_length=1, max_length=40)
    sap_bwart: str | None = Field(default=None, max_length=15)
    product_name: str | None = Field(default=None, max_length=200)
    product_image_url: str | None = Field(default=None, max_length=500)
    producer_name: str = Field(min_length=1, max_length=200)
    producer_address: str = Field(min_length=1, max_length=300)
    origin_province: str = Field(min_length=1, max_length=150)
    applied_standard: str = Field(min_length=1, max_length=200)
    manufacture_date: date | None = None
    expiry_date: date | None = None
    retention_until_date: date
    items: list[CteEventItemPayload] = Field(min_length=1)
    genealogy_edges: list[GenealogyEdgePayload] = Field(default_factory=list)
    mass_balance_summary: MassBalanceSummaryPayload | None = None
    handling_units: list[HandlingUnitPayload] = Field(default_factory=list)

    @field_validator("location_gln")
    @classmethod
    def check_location_gln(cls, v: str) -> str:
        return _validate_gln13_value(v)

    @field_validator("partner_gln")
    @classmethod
    def check_partner_gln(cls, v: str | None) -> str | None:
        return _validate_gln13_value(v) if v is not None else None

    @field_validator("product_image_url")
    @classmethod
    def check_image_url(cls, v: str | None) -> str | None:
        return _validate_http_url(v, "product_image_url") if v is not None else None

    @model_validator(mode="after")
    def check_dates_and_retention(self) -> RegulatorCteEventPayload:
        if self.manufacture_date and self.expiry_date and self.expiry_date <= self.manufacture_date:
            raise ValueError("expiry_date must be strictly after manufacture_date.")
        if self.expiry_date:
            min_ret = _add_12_months(self.expiry_date)
            if self.retention_until_date < min_ret:
                raise ValueError(
                    f"retention_until_date ({self.retention_until_date}) must be >= "
                    f"expiry_date + 12 months ({min_ret}) per Decree 37/2026 Art. 53 Cl. 3."
                )
        return self


class RegulatorCteEventResponse(_StrictModel):
    """201 Created response returning Decree 372 GS1 Digital Link UID."""

    event_id: str
    idempotency_key: str
    status: Literal["ACCEPTED"] = "ACCEPTED"
    uid_digital_link: str
    retention_until_date: date
    recorded_at: datetime

    @field_validator("uid_digital_link")
    @classmethod
    def check_uid_url(cls, v: str) -> str:
        return _validate_http_url(v, "uid_digital_link")


class RegulatorBatchDossierResponse(_StrictModel):
    """GET /api/v1/national-txng/batches/{batch_uid}/regulator-view (9-field Art. 23 Cl. 5)."""

    batch_uid: str
    matnr: str
    mtart: MaterialType
    product_name: str
    product_image_url: str | None = None
    gtin_14: str | None = None
    batch_ai10: str
    uid_digital_link: str
    producer_name: str
    producer_address: str
    producer_gln: str
    origin_province: str
    manufacture_date: date
    expiry_date: date
    retention_until_date: date
    applied_standard: str
    puc_code: str | None = None
    cert_std: str | None = None
    moisture_pct: Decimal | None = None
    qa_status: QaStatus
    recall_status: RecallStatus
    recall_reason: str | None = None
    cte_events: list[RegulatorCteEventPayload] = Field(default_factory=list)
    genealogy_edges: list[GenealogyEdgePayload] = Field(default_factory=list)
    mass_balance_summary: MassBalanceSummaryPayload | None = None
    handling_units: list[HandlingUnitPayload] = Field(default_factory=list)

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str | None) -> str | None:
        return _validate_gtin14_value(v) if v is not None else None

    @field_validator("batch_ai10")
    @classmethod
    def check_batch_ai10(cls, v: str) -> str:
        return _validate_batch_ai10_value(v)

    @field_validator("producer_gln")
    @classmethod
    def check_producer_gln(cls, v: str) -> str:
        return _validate_gln13_value(v)

    @field_validator("uid_digital_link")
    @classmethod
    def check_uid_url(cls, v: str) -> str:
        return _validate_http_url(v, "uid_digital_link")


# =============================================================================
# 3. E-Label (Public Consumer View — 7 fields Art. 23 Cl. 7, Art. 52 Cl. 6-7)
# =============================================================================


class PublicConsumerLabelPayload(_StrictModel):
    """POST /api/v1/e-label/publish & GET /api/v1/e-label/{gtin_14}/{batch_ai10}.

    Strictly excludes all [RESTRICTED] commercial fields and B2B partner/logistics
    fields (customer_gln, supplier_gln, sscc_18, vbeln, ebeln, aufnr).
    """

    gtin_14: str
    batch_ai10: str
    uid_digital_link: str
    product_name: str = Field(min_length=1, max_length=200)
    product_image_url: str = Field(min_length=10, max_length=500)
    pack_spec: str = Field(min_length=1, max_length=100)
    net_weight_kg: Decimal = Field(gt=Decimal("0"))
    producer_name: str = Field(min_length=1, max_length=200)
    producer_address: str = Field(min_length=1, max_length=300)
    producer_gln: str
    origin_province: str = Field(min_length=1, max_length=150)
    puc_codes: list[str] = Field(min_length=1)
    manufacture_date: date
    expiry_date: date
    retention_until_date: date
    applied_standard: str = Field(min_length=1, max_length=200)
    cert_standard: str = Field(min_length=1, max_length=100)
    moisture_pct: Decimal = Field(ge=Decimal("0"), lt=Decimal("15.0"))
    process_summary: str = Field(min_length=1, max_length=500)
    recall_status: RecallStatus = "ACTIVE"
    recall_reason: str | None = None
    recalled_at: datetime | None = None

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str) -> str:
        return _validate_gtin14_value(v)

    @field_validator("batch_ai10")
    @classmethod
    def check_batch_ai10(cls, v: str) -> str:
        return _validate_batch_ai10_value(v)

    @field_validator("producer_gln")
    @classmethod
    def check_producer_gln(cls, v: str) -> str:
        return _validate_gln13_value(v)

    @field_validator("uid_digital_link")
    @classmethod
    def check_uid_url(cls, v: str) -> str:
        return _validate_http_url(v, "uid_digital_link")

    @field_validator("product_image_url")
    @classmethod
    def check_image_url(cls, v: str) -> str:
        return _validate_http_url(v, "product_image_url")

    @model_validator(mode="after")
    def check_dates_and_retention(self) -> PublicConsumerLabelPayload:
        if self.expiry_date <= self.manufacture_date:
            raise ValueError("expiry_date must be strictly after manufacture_date.")
        min_ret = _add_12_months(self.expiry_date)
        if self.retention_until_date < min_ret:
            raise ValueError(
                f"retention_until_date ({self.retention_until_date}) must be >= "
                f"expiry_date + 12 months ({min_ret}) per Decree 37/2026 Art. 53 Cl. 3."
            )
        return self


class PublicConsumerLabelPublishResponse(_StrictModel):
    """201 Created response for E-Label publishing."""

    gtin_14: str
    batch_ai10: str
    uid_digital_link: str
    public_url: str
    status: Literal["PUBLISHED"] = "PUBLISHED"
    published_at: datetime


class RecallAlertPayload(_StrictModel):
    """POST /api/v1/e-label/recall-alert — Decree 37 Art. 52 Cl. 7 public recall trigger."""

    gtin_14: str
    batch_ai10: str
    recall_reason: str = Field(min_length=5, max_length=500)
    recalled_at: datetime
    contact_hotline: str = Field(min_length=4, max_length=100)
    action_guidance: str = Field(min_length=5, max_length=500)

    @field_validator("gtin_14")
    @classmethod
    def check_gtin14(cls, v: str) -> str:
        return _validate_gtin14_value(v)

    @field_validator("batch_ai10")
    @classmethod
    def check_batch_ai10(cls, v: str) -> str:
        return _validate_batch_ai10_value(v)


class RecallAlertResponse(_StrictModel):
    """200 OK response confirming public recall warning is live on E-Label."""

    gtin_14: str
    batch_ai10: str
    uid_digital_link: str
    recall_status: Literal["RECALLED"] = "RECALLED"
    recall_reason: str
    recalled_at: datetime
    alert_published_at: datetime


# =============================================================================
# 4. Mock Fault Injection Admin & Standardized Error Response
# =============================================================================


class FaultModeRequest(_StrictModel):
    """POST /api/v1/mock-admin/fault-mode — toggle HTTP 503 simulation (ERR-12)."""

    simulate_503: bool
    target_system: TargetSystem | None = None


class FaultModeResponse(_StrictModel):
    """200 OK response after updating fault simulation mode."""

    simulate_503: bool
    target_system: TargetSystem | None = None
    updated_at: datetime


class MockResetResponse(_StrictModel):
    """200 OK response after resetting Mock National Platform in-memory state."""

    status: Literal["RESET_OK"] = "RESET_OK"
    cleared_records: int = Field(ge=0)
    reset_at: datetime


class ErrorResponse(_StrictModel):
    """Standardized error envelope for HTTP 404, 409, 422, and 503."""

    status_code: int
    error_code: str
    message: str
    idempotency_key: str | None = None
    detail: str | None = None
    timestamp: datetime
