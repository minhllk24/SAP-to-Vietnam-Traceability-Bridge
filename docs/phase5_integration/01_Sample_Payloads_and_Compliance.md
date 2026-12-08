# ĐẶC TẢ ĐỐI CHIẾU PHÁP LÝ & MẪU JSON PAYLOAD (PHASE 5 — INTEGRATION)

**Dự án:** SAP-to-Vietnam Traceability Bridge (Clean Core PoC — Tổ hợp Chế biến Thanh long Long Châu, Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)`)  
**Hợp đồng API chuẩn:** [`API_Contract.yaml`](API_Contract.yaml) (OpenAPI 3.0.3)  
**Pydantic v2 Models dùng chung:** `src/integration/schemas.py` (`ConfigDict(extra="forbid")`)

---

## 1. Bảng Đối chiếu Pháp lý Chính xác (NĐ 37/2026/NĐ-CP & NĐ 372/2026/NĐ-CP)

| Căn cứ pháp lý | Nội dung quy định cốt lõi | Hệ thống đích & Endpoint áp dụng | Ánh xạ trường JSON & Cơ chế kiểm soát |
|---|---|---|---|
| **Khoản 5 Điều 23** NĐ 37/2026/NĐ-CP | **9 trường dữ liệu TXNG bắt buộc** trong hệ thống quản lý (a: Tên SP; b: Ảnh SP; c: Tên đơn vị SXKD; d: Địa chỉ SXKD; đ: Xuất xứ; e: CTE & thời gian; g: Thương hiệu/số lô; h: HSD; i: Tiêu chuẩn/quy chuẩn áp dụng). | **Cổng TXNG Quốc gia (`NATIONAL_TXNG`)**<br>`POST /api/v1/national-txng/cte-events`<br>`GET /api/v1/national-txng/batches/{batch_uid}/regulator-view` | `RegulatorCteEventPayload` & `RegulatorBatchDossierResponse`: đủ 9 trường gồm `product_name`, `product_image_url` *(điểm b)*, `producer_name`, `producer_address`, `origin_province`, `items` + `genealogy_edges` + `mass_balance_summary` *(điểm e)*, `batch_ai10`, `expiry_date`, `applied_standard` *(điểm i)*, kèm `partner_gln` & `handling_units` (`sscc_18`). |
| **Khoản 7 Điều 23** NĐ 37/2026/NĐ-CP | **7 trường công khai cho người tiêu dùng** (`a, b, c, d, đ, g, h`); không bắt buộc công khai sự kiện CTE chi tiết nội bộ & đối tác B2B. | **VNPC & Nhãn điện tử (`VNPC`, `E_LABEL`)**<br>`POST /api/v1/vnpc/products`<br>`POST /api/v1/e-label/publish`<br>`GET /api/v1/e-label/{gtin_14}/{batch_ai10}` | `PublicConsumerLabelPayload`: công khai `product_name`, `product_image_url` *(điểm b)*, `producer_name`, `producer_address`, `origin_province`, `batch_ai10`, `manufacture_date`, `expiry_date`, `applied_standard` *(điểm i — minh bạch chất lượng)*, `puc_codes`, `moisture_pct`, `process_summary`. **Chặn 100%** trường B2B & giá thương mại qua `ConfigDict(extra="forbid")`. |
| **Khoản 9 Điều 23** NĐ 37/2026/NĐ-CP | Quy định chung về quản lý, kết nối và thời gian lưu trữ dữ liệu TXNG. | Toàn bộ `NATIONAL_TXNG` & `integration.int_audit_log` | `retention_until_date` bắt buộc trên mọi sự kiện CTE và nhật ký đồng bộ, khóa tối thiểu `>= expiry_date + 12 months`. |
| **Khoản 6 Điều 52** NĐ 37/2026/NĐ-CP | Người tiêu dùng phải truy cập trực tiếp nhãn điện tử **không cần đăng nhập** hay cài ứng dụng riêng. | `GET /api/v1/e-label/{gtin_14}/{batch_ai10}` | Khai báo `security: []` trong OpenAPI 3.0.3; trả trực tiếp `PublicConsumerLabelPayload` không qua bước xác thực. |
| **Khoản 7 Điều 52** NĐ 37/2026/NĐ-CP | Khi sản phẩm bị thu hồi, nhãn điện tử **bắt buộc hiển thị cảnh báo thu hồi** công khai tức thời. | `POST /api/v1/e-label/recall-alert` | `RecallAlertPayload` cập nhật ngay `recall_status = "RECALLED"`, `recall_reason`, `recalled_at`, kèm `contact_hotline` & `action_guidance` lên nhãn điện tử công khai. |
| **Khoản 3 Điều 53** NĐ 37/2026/NĐ-CP | Lưu trữ toàn bộ nội dung nhãn điện tử & lịch sử thay đổi tối thiểu **12 tháng kể từ ngày hết hạn sử dụng (HSD)**. | Mọi Payload có `expiry_date` (`RegulatorCteEventPayload`, `PublicConsumerLabelPayload`) | Pydantic `@model_validator` khóa cứng `retention_until_date >= expiry_date + 12 months` (khớp PostgreSQL `chk_can_batches_retention`). |
| **NĐ 372/2026/NĐ-CP** *(hiệu lực 01/01/2027)* | Cấp mã định danh sản phẩm **UID chuẩn GS1 Digital Link** tự động, miễn phí trên Nền tảng quốc gia; 4 nhóm sự kiện theo dõi (Khoản 3 Điều 11). | `POST /api/v1/national-txng/cte-events` *(Response `201`)* | Trả về `uid_digital_link`:<br>• Lô `FERT`: `https://id.txng.gov.vn/01/{gtin_14}/10/{batch_ai10}`<br>• Pa-lét: `https://id.txng.gov.vn/00/{sscc_18}`<br>• Lô `ROH`: `https://id.txng.gov.vn/251/{batch_ai10}` |

---

## 2. Phân tách Quyền Hiển thị & Chính sách Privacy Whitelist

| Phân loại trường dữ liệu | Ví dụ cụ thể | VNPC (`VnpcProductPayload`) | Cổng TXNG (`RegulatorCteEventPayload`) | Nhãn điện tử (`PublicConsumerLabelPayload`) |
|---|---|:---:|:---:|:---:|
| **Public Consumer (7 trường K7 Đ23 + chuẩn áp dụng)** | `gtin_14`, `product_name`, `product_image_url`, `applied_standard`, `producer_*`, `puc_codes`, `expiry_date` | ✅ | ✅ | ✅ |
| **Regulator / B2B Supply Chain (K5 Đ23)** | `partner_gln`, `supplier_gln`, `customer_gln`, `sscc_18`, `vbeln`, `aufnr`, `genealogy_edges`, `mass_balance_summary` | ❌ (`422`) | ✅ | ❌ (`422`) |
| **Commercial Sensitive `[RESTRICTED]`** | `unit_price_vnd`, `contract_value_vnd`, `profit_margin`, `purchase_price`, `sales_price` | ❌ (`422`) | ❌ (`422`) | ❌ (`422`) |

---

## 3. Bộ 5 Mẫu JSON Payload Thực tế (Trích từ Clean Dataset Thuận Mỹ)

### Mẫu 1 — `POST /api/v1/vnpc/products` (Sản phẩm `FG-DF-MIX-500G` / `08936012340044`)

**Header:** `X-Idempotency-Key: VNPC-PROD-08936012340044::VNPC`

```json
{
  "gtin_14": "08936012340044",
  "product_name": "Thanh long sấy lạnh thập cẩm Đỏ-Trắng gói 500g",
  "product_image_url": "https://cdn.longchaudragonfruit.vn/products/08936012340044.jpg",
  "pack_spec": "Gói 500g (PAC)",
  "net_weight_kg": 0.500,
  "producer_name": "Tổ hợp Chế biến Thanh long Long Châu",
  "producer_address": "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)",
  "producer_gln": "8936012349009",
  "origin_province": "Tỉnh Tây Ninh (Long An cũ)",
  "applied_standard": "TCCS 01:2026/LC-TL | TCVN 12850:2019",
  "cert_standard": "GlobalGAP/VietGAP"
}
```

---

### Mẫu 2 — `POST /api/v1/national-txng/cte-events` (Sự kiện `CTE-TRANSFORMATION-10000452` — Kịch bản Gộp lô `N → 1`)

**Header:** `X-Idempotency-Key: CTE-TRANSFORMATION-10000452::NATIONAL_TXNG`

**Request Body (`RegulatorCteEventPayload`):**
```json
{
  "event_id": "CTE-TRANSFORMATION-10000452",
  "cte_type": "TRANSFORMATION",
  "event_ts": "2026-11-04T14:00:00+07:00",
  "location_gln": "8936012349023",
  "partner_gln": null,
  "sap_doc_type": "PROD_ORDER",
  "sap_doc_ref": "10000452",
  "sap_bwart": "261/551/101",
  "product_name": "Thanh long sấy lạnh thập cẩm Đỏ-Trắng gói 500g",
  "product_image_url": "https://cdn.longchaudragonfruit.vn/products/08936012340044.jpg",
  "producer_name": "Tổ hợp Chế biến Thanh long Long Châu",
  "producer_address": "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)",
  "origin_province": "Tỉnh Tây Ninh (Long An cũ)",
  "applied_standard": "TCCS 01:2026/LC-TL | TCVN 12850:2019",
  "manufacture_date": "2026-11-04",
  "expiry_date": "2027-11-04",
  "retention_until_date": "2028-11-04",
  "items": [
    {
      "item_role": "INPUT",
      "batch_uid": "RM-DF-RED-FRESH#RM20261103R03",
      "gtin_14": null,
      "sscc_18": null,
      "qty_entry": 300.000,
      "uom_entry": "KG",
      "qty_kg": 300.000
    },
    {
      "item_role": "INPUT",
      "batch_uid": "RM-DF-WHT-FRESH#RM20261103W02",
      "gtin_14": null,
      "sscc_18": null,
      "qty_entry": 300.000,
      "uom_entry": "KG",
      "qty_kg": 300.000
    },
    {
      "item_role": "OUTPUT",
      "batch_uid": "FG-DF-MIX-500G#FG20261104M01",
      "gtin_14": "08936012340044",
      "sscc_18": null,
      "qty_entry": 140.000,
      "uom_entry": "PAC",
      "qty_kg": 70.000
    },
    {
      "item_role": "SCRAP",
      "batch_uid": "RM-DF-RED-FRESH#RM20261103R03",
      "gtin_14": null,
      "sscc_18": null,
      "qty_entry": 22.500,
      "uom_entry": "KG",
      "qty_kg": 22.500
    },
    {
      "item_role": "SCRAP",
      "batch_uid": "RM-DF-WHT-FRESH#RM20261103W02",
      "gtin_14": null,
      "sscc_18": null,
      "qty_entry": 22.500,
      "uom_entry": "KG",
      "qty_kg": 22.500
    },
    {
      "item_role": "PROCESS_LOSS",
      "batch_uid": null,
      "gtin_14": null,
      "sscc_18": null,
      "qty_entry": 485.000,
      "uom_entry": "KG",
      "qty_kg": 485.000
    }
  ],
  "genealogy_edges": [
    {
      "parent_batch_uid": "RM-DF-RED-FRESH#RM20261103R03",
      "child_batch_uid": "FG-DF-MIX-500G#FG20261104M01",
      "aufnr": "10000452",
      "allocation_ratio": 0.500000,
      "allocated_input_kg": 300.000,
      "allocated_output_kg": 35.000,
      "allocated_scrap_kg": 22.500,
      "allocated_process_loss_kg": 242.500
    },
    {
      "parent_batch_uid": "RM-DF-WHT-FRESH#RM20261103W02",
      "child_batch_uid": "FG-DF-MIX-500G#FG20261104M01",
      "aufnr": "10000452",
      "allocation_ratio": 0.500000,
      "allocated_input_kg": 300.000,
      "allocated_output_kg": 35.000,
      "allocated_scrap_kg": 22.500,
      "allocated_process_loss_kg": 242.500
    }
  ],
  "mass_balance_summary": {
    "input_261_kg": 600.000,
    "output_101_kg": 70.000,
    "scrap_551_kg": 45.000,
    "process_loss_kg": 485.000,
    "variance_kg": 0.000,
    "is_balanced": true
  },
  "handling_units": []
}
```

**Response `201 Created` (`RegulatorCteEventResponse`):**
```json
{
  "event_id": "CTE-TRANSFORMATION-10000452",
  "idempotency_key": "CTE-TRANSFORMATION-10000452::NATIONAL_TXNG",
  "status": "ACCEPTED",
  "uid_digital_link": "https://id.txng.gov.vn/01/08936012340044/10/FG20261104M01",
  "retention_until_date": "2028-11-04",
  "recorded_at": "2026-11-04T14:05:00+07:00"
}
```

---

### Mẫu 3 — `POST /api/v1/e-label/publish` & `GET /api/v1/e-label/08936012340044/FG20261104M01` (Public Consumer View — 7 trường Khoản 7 Điều 23)

**Header (`POST`):** `X-Idempotency-Key: ELABEL-08936012340044-FG20261104M01::E_LABEL`  
**Xác thực (`GET`):** Không yêu cầu đăng nhập (Khoản 6 Điều 52 NĐ 37/2026/NĐ-CP)

```json
{
  "gtin_14": "08936012340044",
  "batch_ai10": "FG20261104M01",
  "uid_digital_link": "https://id.txng.gov.vn/01/08936012340044/10/FG20261104M01",
  "product_name": "Thanh long sấy lạnh thập cẩm Đỏ-Trắng gói 500g",
  "product_image_url": "https://cdn.longchaudragonfruit.vn/products/08936012340044.jpg",
  "pack_spec": "Gói 500g (PAC)",
  "net_weight_kg": 0.500,
  "producer_name": "Tổ hợp Chế biến Thanh long Long Châu",
  "producer_address": "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)",
  "producer_gln": "8936012349009",
  "origin_province": "Tỉnh Tây Ninh (Long An cũ)",
  "puc_codes": [
    "VN-LAOT-0045",
    "VN-LAOT-0112"
  ],
  "manufacture_date": "2026-11-04",
  "expiry_date": "2027-11-04",
  "retention_until_date": "2028-11-04",
  "applied_standard": "TCCS 01:2026/LC-TL | TCVN 12850:2019",
  "cert_standard": "GlobalGAP/VietGAP",
  "moisture_pct": 13.10,
  "process_summary": "Sơ chế kho mát SL01 -> Sấy lạnh bơm nhiệt HACCP SL02 -> Đóng gói kiểm định QA đạt chuẩn (<15% độ ẩm)",
  "recall_status": "ACTIVE",
  "recall_reason": null,
  "recalled_at": null
}
```

---

### Mẫu 4 — `POST /api/v1/e-label/recall-alert` (Kích hoạt Cảnh báo Thu hồi cho `FG20261103R01` — Khoản 7 Điều 52)

**Header:** `X-Idempotency-Key: RECALL-08936012340013-FG20261103R01::E_LABEL`

```json
{
  "gtin_14": "08936012340013",
  "batch_ai10": "FG20261103R01",
  "recall_reason": "Cảnh báo thu hồi giả định (Mock Recall UC-04) khoanh vùng từ lô nguyên liệu RM20261101R01 (giao khách hàng CUS-VN-001, Delivery 80000501).",
  "recalled_at": "2026-11-08T10:00:00+07:00",
  "contact_hotline": "1900-6889 (Tổ hợp Thanh long Long Châu)",
  "action_guidance": "Quý khách vui lòng ngừng sử dụng sản phẩm thuộc lô FG20261103R01 và liên hệ điểm bán hoặc hotline 1900-6889 để đổi trả/thu hồi miễn phí."
}
```

---

### Mẫu 5 — Standardized Error Responses (`409 Conflict` & `503 Service Unavailable`)

#### 5a. `HTTP 409 Conflict` (`ERR-11` — Duplicate `X-Idempotency-Key`)
```json
{
  "status_code": 409,
  "error_code": "DUPLICATE_IDEMPOTENCY_KEY",
  "message": "Idempotency key 'CTE-TRANSFORMATION-10000452::NATIONAL_TXNG' has already been processed.",
  "idempotency_key": "CTE-TRANSFORMATION-10000452::NATIONAL_TXNG",
  "detail": "Adapter should treat 409 as SKIPPED_409 (already synced) without creating duplicates.",
  "timestamp": "2026-11-04T14:06:00+07:00"
}
```

#### 5b. `HTTP 503 Service Unavailable` (`ERR-12` — National Portal Maintenance / Fault Mode)
```json
{
  "status_code": 503,
  "error_code": "UPSTREAM_SERVICE_UNAVAILABLE",
  "message": "Mock National Platform is currently in simulated 503 maintenance mode.",
  "idempotency_key": "CTE-SHIPPING-80000501::NATIONAL_TXNG",
  "detail": "Adapter should persist sanitized payload into integration.int_retry_queue (status=PENDING) for exponential-backoff replay.",
  "timestamp": "2026-11-06T17:05:00+07:00"
}
```
