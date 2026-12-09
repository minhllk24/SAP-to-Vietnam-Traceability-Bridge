# THIẾT KẾ CƠ CHẾ CHỊU LỖI, CHỐNG TRÙNG LẶP & KIỂM TOÁN TÍCH HỢP (ERROR HANDLING DESIGN)

**Dự án:** SAP-to-Vietnam Traceability Bridge (Clean Core PoC — Tổ hợp Chế biến Thanh long Long Châu, Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)`)  
**Giai đoạn:** Phase 5 — Integration Adapter & Mock National Platform  
**Mã nguồn triển khai:** [`src/integration/destination_adapter.py`](../../src/integration/destination_adapter.py) | [`src/integration/mock_national_api.py`](../../src/integration/mock_national_api.py) | [`src/integration/schemas.py`](../../src/integration/schemas.py)

---

## 1. Tổng quan Kiến trúc Chịu lỗi & Đối chiếu 1:1 sang SAP BTP Integration Suite

Trong kiến trúc **SAP Clean Core**, mọi tương tác với hệ thống bên ngoài (VNPC, Cổng TXNG Quốc gia, Nhãn điện tử NĐ 372) được tách hoàn toàn khỏi nhân SAP S/4HANA sang tầng Middleware độc lập. PoC Python/PostgreSQL này mô phỏng trung thực các mẫu thiết kế chịu lỗi chuẩn doanh nghiệp (*Enterprise Integration Patterns*) để có thể ánh xạ trực tiếp **1:1** sang **SAP BTP Integration Suite** khi đưa lên môi trường Production:

| Thành phần trong PoC (`Phase 5`) | Vai trò kỹ thuật | Thành phần tương ứng trên SAP BTP Integration Suite |
|---|---|---|
| `src/integration/destination_adapter.py` | Orchestrator đọc tầng `canonical.*`, dựng payload, định tuyến tới 3 hệ thống đích | **Cloud Integration (CPI) iFlow** (Content Modifier, Router, Request-Reply Receiver Adapter) |
| Header `X-Idempotency-Key` (`{base_key}::{target}`) | Khóa định danh chống ghi trùng theo từng đích độc lập | **Idempotent Process Call** + **Idempotency Repository** trên CPI |
| `integration.int_retry_queue` (`status = 'PENDING'`) | Hàng đợi bền vững trên PostgreSQL lưu payload khi gặp `HTTP 503` / lỗi mạng kèm `next_retry_at` | **SAP Event Mesh / JMS Queue** hoặc **CPI Data Store Retry Pattern** |
| `process_retry_queue()` (`delay = 2^n` giây) | Worker thử lại tự động theo thuật toán Exponential Backoff | **Timer-triggered Retry iFlow** cấu hình Retry Interval & Max Retries |
| Trạng thái `DEAD_LETTER` (`retry_count >= max_retries`) | Cách ly sự kiện thất bại quá ngưỡng để vận hành kiểm tra thủ công, chống vòng lặp vô hạn | **Dead Letter Queue (DLQ)** + Cảnh báo SAP Cloud ALM / Alert Notification |
| `integration.int_audit_log` (Append-Only JSONB) | Nhật ký bất biến lưu HTTP status, `sync_outcome`, `returned_uid_link`, `request_payload_sanitized` và `retention_until_date` | **Message Processing Log (MPL)** + **Audit Log Service** (Archive >= 12 tháng sau HSD) |
| Pydantic v2 `ConfigDict(extra="forbid")` + `_assert_payload_clean` | Kiểm lọc phòng thủ kép chặn trường nhạy cảm thương mại & dữ liệu B2B | **Content Filter / XML-JSON Schema Validator** + **API Management Policy** |

---

## 2. Cơ chế Chống trùng lặp (Idempotency Design — `ERR-11` / `HTTP 409`)

### 2.1. Quy ước Khóa 2 tầng (Target-Scoped Idempotency Key)
Vì cùng một sự kiện nghiệp vụ hoặc cùng một lô sản phẩm có thể cần đồng bộ sang nhiều hệ thống đích khác nhau (ví dụ `NATIONAL_TXNG` nhận sự kiện CTE còn `E_LABEL` nhận nhãn công khai), mọi khóa idempotency gửi qua HTTP Header `X-Idempotency-Key` đều phải có hậu tố định danh hệ thống đích theo mẫu `{base_key}::{target_system}`:

- **VNPC:** `VNPC-PRODUCT-{gtin_14}::VNPC`
- **Cổng TXNG Quốc gia:** `{can_cte_events.idempotency_key}::NATIONAL_TXNG` (ví dụ `CTE-TRANSFORMATION-10000451::NATIONAL_TXNG`, `CTE-SHIPPING-80000501::NATIONAL_TXNG`)
- **Nhãn điện tử (Publish):** `ELABEL-PUBLISH-{gtin_14}-{batch_ai10}::E_LABEL`
- **Nhãn điện tử (Recall Alert):** `RECALL-ALERT-{gtin_14}-{batch_ai10}::E_LABEL`

### 2.2. Thứ tự Chốt chặn Bắt buộc: Kiểm tra `HTTP 503` TRƯỚC `HTTP 409`
Trên phía máy chủ tiếp nhận (`mock_national_api.py`), thứ tự kiểm tra chốt chặn được khóa cứng:
1. Kiểm tra tính hợp lệ Header & Schema (`HTTP 422`).
2. Kiểm tra trạng thái bảo trì/gián đoạn (`HTTP 503 Service Unavailable`) — **tuyệt đối KHÔNG ghi `X-Idempotency-Key` vào kho đã xử lý** khi trả `503`.
3. Kiểm tra trùng lặp `X-Idempotency-Key` (`HTTP 409 Conflict`).
4. Ghi dữ liệu thành công (`HTTP 200/201`) → lúc này mới chốt `X-Idempotency-Key` vào kho đã xử lý.

Thiết kế này đảm bảo: nếu lần gửi đầu thất bại do `503`, Worker thử lại bằng **đúng khóa `X-Idempotency-Key` gốc** sẽ được tiếp nhận thành công `201 Created`; ngược lại, nếu lần gửi đầu đã thành công nhưng Adapter chạy lại (replay batch), hệ thống đích trả `409 Conflict` và Adapter ghi nhận `sync_outcome = 'SKIPPED_409'` vào `int_audit_log` mà **không** đẩy vào hàng đợi retry và **không** tạo bản ghi trùng.

---

## 3. Cơ chế Thử lại Tự động & Dead Letter Queue (`ERR-12` / `HTTP 503`)

### 3.1. Phân loại Lỗi Retryable vs. Non-Retryable

| Nhóm lỗi | Mã HTTP / Ngoại lệ | Hành động của `destination_adapter.py` | Ghi nhận `int_audit_log` | Trạng thái `int_retry_queue` |
|---|---|---|---|---|
| **Thành công** | `200 OK`, `201 Created` | Lưu `returned_uid_link` (nếu có), hoàn tất | `SUCCESS` | Không tạo (hoặc cập nhật `SUCCEEDED` nếu đang retry) |
| **Trùng lặp an toàn** | `409 Conflict` | Bỏ qua an toàn, không thử lại | `SKIPPED_409` | Không tạo (hoặc đóng `SUCCEEDED` nếu retry gặp 409) |
| **Lỗi tạm thời (Retryable)** | `503 Service Unavailable`, `httpx.RequestError` (Timeout / Connection Reset) | Đẩy payload đã sanitize vào `int_retry_queue` (chống trùng dòng `PENDING`), tính lịch Exponential Backoff `2^n` giây | `RETRY_503` (hoặc `FAILED` khi chạm `max_retries`) | `PENDING` → `SUCCEEDED` hoặc `DEAD_LETTER` |
| **Lỗi dữ liệu / nghiệp vụ (Non-Retryable)** | `400`, `404`, `422 Unprocessable Entity` | Không tự thử lại (cần sửa dữ liệu hoặc kiểm tra thứ tự đồng bộ) | `FAILED` | Không xếp hàng đợi (nếu phát sinh khi retry → `DEAD_LETTER`) |

### 3.2. Công thức Exponential Backoff & Chống Lặp Vô hạn
- Cấu hình mặc định: `max_retries = 3`.
- Công thức giãn cách thời gian giữa các lần thử lại: $\Delta t = 2^{\text{retry\_count}}$ giây (**lần 1: 2 giây → lần 2: 4 giây → lần 3: 8 giây**).
- Khi `retry_count + 1 >= max_retries` mà đích vẫn trả `503`, bản ghi chuyển dứt khoát sang trạng thái **`DEAD_LETTER`** (dừng retry tự động, ghi `sync_outcome = 'FAILED'` vào `int_audit_log` và giữ nguyên `last_error` + `payload_json` để đội vận hành xử lý thủ công).

### 3.3. Sơ đồ Vòng đời Trạng thái Đồng bộ (State Machine)

```mermaid
stateDiagram-v2
    [*] --> DISPATCHING: Build & Validate Pydantic (extra=forbid)\n+ _assert_payload_clean()

    DISPATCHING --> AUDIT_SUCCESS: HTTP 200 / 201
    DISPATCHING --> AUDIT_SKIPPED_409: HTTP 409 Conflict (ERR-11)
    DISPATCHING --> AUDIT_FAILED_4XX: HTTP 400 / 404 / 422
    DISPATCHING --> RETRY_PENDING: HTTP 503 / NetworkError (ERR-12)\n[retry_count=0, next_retry=+2s]

    RETRY_PENDING --> REPLAYING: process_retry_queue()\n[next_retry_at <= now() or --force-now]

    REPLAYING --> RETRY_SUCCEEDED: HTTP 200 / 201 / 409\n[status=SUCCEEDED, log SUCCESS/SKIPPED_409]
    REPLAYING --> RETRY_PENDING: HTTP 503 & new_count < max_retries\n[backoff = 2^new_count sec, log RETRY_503]
    REPLAYING --> DEAD_LETTER: HTTP 503 & new_count >= max_retries\n(hoặc 4xx non-retryable)\n[status=DEAD_LETTER, log FAILED]

    AUDIT_SUCCESS --> [*]
    AUDIT_SKIPPED_409 --> [*]
    AUDIT_FAILED_4XX --> [*]
    RETRY_SUCCEEDED --> [*]
    DEAD_LETTER --> [*]: Manual Operations Triage
```

---

## 4. Cơ chế Phòng thủ Kép Bảo vệ Dữ liệu Nhạy cảm (Privacy & Compliance Guard)

Để bảo đảm **0% rò rỉ dữ liệu thương mại `[RESTRICTED]`** và **0% rò rỉ đối tác B2B lên nhãn công khai**, Adapter áp dụng kiến trúc **Defense-in-Depth 2 lớp**:

1. **Lớp 1 — Strict Whitelist Schema (Pydantic v2 `ConfigDict(extra="forbid")`):**
   - Toàn bộ các model đầu ra trong `src/integration/schemas.py` (`VnpcProductPayload`, `RegulatorCteEventPayload`, `PublicConsumerLabelPayload`, `RecallAlertPayload`) đều chặn cứng mọi thuộc tính ngoài danh sách trắng (`ValidationError: extra_forbidden`).
2. **Lớp 2 — Recursive Payload Sanitizer (`_assert_payload_clean`):**
   - Thực thi **2 lần** trước khi gọi `httpx.Client.post(...)` và trước khi lưu cột `request_payload_sanitized` vào `integration.int_audit_log`, duyệt đệ quy toàn bộ cây JSON (kể cả object lồng nhau trong `items`, `genealogy_edges`, `handling_units`):
     + Với **`VNPC`** và **`E_LABEL`**: chặn 100% tập `PUBLIC_FORBIDDEN_FIELDS` (`unit_price_vnd`, `contract_value_vnd`, `profit_margin`, `purchase_price`, `sales_price`, `customer_gln`, `supplier_gln`, `kunnr`, `lifnr`, `vbeln`, `ebeln`, `aufnr`, `sscc_18`).
     + Với **`NATIONAL_TXNG`** (Regulator View): chặn 100% tập `RESTRICTED_COMMERCIAL_FIELDS` (`unit_price_vnd`, `contract_value_vnd`, `profit_margin`, `purchase_price`, `sales_price`), đồng thời cho phép truyền `partner_gln`, `handling_units` (`sscc_18`, `customer_gln`) phục vụ thanh tra theo Khoản 5 Điều 23 NĐ 37/2026.

---

## 5. Chính sách Lưu vết Kiểm toán & Tuân thủ Pháp lý (Audit Trail & Retention)

| Yêu cầu pháp lý | Cơ chế thực thi trong PostgreSQL & Adapter |
|---|---|
| **Khoản 3 Điều 53 NĐ 37/2026/NĐ-CP** *(Lưu trữ >= 12 tháng kể từ ngày hết hạn sử dụng — HSD)* | Mọi dòng trong `integration.int_audit_log` đều bắt buộc lưu `retention_until_date DATE NOT NULL` kế thừa trực tiếp từ `canonical.can_batches.retention_until_date` (`vfdat + INTERVAL '12 months'`). |
| **Khoản 5 & Khoản 9 Điều 23 NĐ 37/2026/NĐ-CP** *(9 trường quản lý & lưu trữ dữ liệu TXNG)* | Toàn bộ 33 sự kiện CTE gửi lên `NATIONAL_TXNG` được lưu bản chụp `request_payload_sanitized` (JSONB) kèm mã `returned_uid_link` (chuẩn GS1 Digital Link theo **NĐ 372/2026/NĐ-CP**) theo cơ chế **Append-Only** (chỉ `INSERT`, không `UPDATE`/`DELETE` lịch sử đã đồng bộ). |
| **Khoản 7 Điều 23 & Khoản 6 Điều 52 NĐ 37/2026/NĐ-CP** *(7 trường công khai, không đăng nhập)* | 6 lô `FERT` xuất bản sang `E_LABEL` chỉ chứa đúng 7 nhóm trường công khai (gồm `product_image_url`, `applied_standard`, danh sách `puc_codes` đầy đủ cả lô gộp `N → 1`). |
| **Khoản 7 Điều 52 NĐ 37/2026/NĐ-CP** *(Cảnh báo thu hồi tức thời trên Nhãn điện tử)* | Hàm `trigger_recall_alert()` cập nhật `canonical.can_batches.recall_status = 'RECALLED'` và gọi ngay `POST /api/v1/e-label/recall-alert`; ghi nhận vào `integration.int_audit_log` với **`event_id = NULL`** (thiết kế DDL riêng cho lệnh thu hồi độc lập, không phụ thuộc CTE mới), còn nếu gặp `503` sẽ gắn neo `CTE-QA_OBSERVATION-{matnr}-{batch_ai10}` vào `int_retry_queue` để thỏa mãn khóa ngoại `fk_int_retry_event`. |
