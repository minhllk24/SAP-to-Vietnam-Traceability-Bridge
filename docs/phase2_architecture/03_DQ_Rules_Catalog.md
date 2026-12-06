# DATA QUALITY RULES CATALOG — SAP-TO-VIETNAM TRACEABILITY BRIDGE

**Mã tài liệu:** `DOC-P2-03`  
**Phiên bản:** 1.0 (Chuẩn SAP MDG / Information Steward — Khóa cứng cho Phase 3–7)  
**Giai đoạn:** Phase 2 — Data Architecture & Governance  
**Tham chiếu đồng bộ:** [`01_Data_Dictionary.md`](01_Data_Dictionary.md), [`02_ERD_Architecture.md`](02_ERD_Architecture.md), [`SAP_to_GS1_Mapping.xlsx`](SAP_to_GS1_Mapping.xlsx)

---

## 1. Nguyên tắc vận hành Data Quality Gate (Clean Core Governance)

Trong kiến trúc **Clean Core Side-by-Side**, mọi dữ liệu đồng bộ từ lõi SAP S/4HANA vào schema `staging` được coi là *chưa kiểm chứng* (Landing Zone). Không có bất kỳ bản ghi lỗi nào được phép lọt vào schema `canonical` hay đẩy ra Hệ sinh thái TXNG Quốc gia. Cơ chế chặn lỗi vận hành theo **2 tầng kiểm soát độc lập**:

1. **Tầng 1 — Data Quality Gate (`src/dq/dq_validator.py`):**
   - Thực thi tự động **8 quy tắc dữ liệu lõi (`DQ-01` đến `DQ-08`)** và **2 quy tắc kiểm soát nghiệp vụ mở rộng (`DQ-09`, `DQ-10`)** ngay trên 12 bảng `staging.stg_*` trước khi ánh xạ sang `governance.xref_*` và `canonical.can_*`.
   - Mọi bản ghi vi phạm mức **`CRITICAL`** bị **chặn tuyệt đối (Hard Block)** tại Gate, ghi vết đầy đủ vào bảng **`governance.dq_exceptions`** kèm `run_id`, `rule_id`, `record_key`, `bad_value`, `error_message` để Data Steward khắc phục tại nguồn SAP.
   - Bản ghi chỉ vi phạm **`WARNING`** (nếu được cấu hình ngoại lệ có phê duyệt) vẫn được ghi log cảnh báo để theo dõi trên Power BI Trang 1.
2. **Tầng 2 — Integration Failover & Resilience (`src/integration/destination_adapter.py`):**
   - Xử lý **2 kịch bản lỗi tích hợp (`INT-01`: Trùng Event ID / `HTTP 409`, `INT-02`: Gián đoạn dịch vụ đích / `HTTP 503` → `int_retry_queue`)** nhằm bao phủ trọn vẹn **10/10 kịch bản lỗi cài cắm** của Project Charter.

### Phạm vi áp dụng quy tắc GTIN theo loại vật tư (`MTART`)
- **Thành phẩm & Đơn vị thương mại (`mtart = 'FERT'`):** Bắt buộc tuân thủ tuyệt đối `DQ-01`, `DQ-02`, `DQ-03` trên cả 2 cấp đơn vị (`PAC` → `GTIN-13` lưu chuẩn `CHAR(14)` và `CS` → `GTIN-14` lưu `CHAR(14)`) cho đủ 4 SKU (`FG-DF-RED-250G`, `FG-DF-RED-500G`, `FG-DF-WHT-250G`, `FG-DF-MIX-500G`).
- **Nguyên liệu tươi đầu vào (`mtart = 'ROH'`):** `RM-DF-RED-FRESH` và `RM-DF-WHT-FRESH` quản lý theo `MATNR + CHARG + Z_PUC_CODE`, **miễn áp dụng** quy tắc bắt buộc GTIN (`DQ-01`, `DQ-03`).
- **Handling Unit Pa-lét (`VEKP-EXIDV`):** Kiểm tra định dạng 18 chữ số & Mod-10 tại `DQ-02`, tách biệt hoàn toàn khỏi `stg_mean`.

---

## 2. Bảng đặc tả chi tiết 10 Quy tắc DQ (`DQ-01`..`DQ-10`) & 2 Kịch bản Tích hợp (`INT-01`..`INT-02`)

| Rule ID | Tên quy tắc | Nhóm | Bảng & Cột Staging kiểm tra | Điều kiện kiểm tra kỹ thuật (SQL / Python Logic) | Severity | Hành động khi vi phạm | Ánh xạ 10 ca lỗi cài cắm (`raw_dirty/`) |
| :---: | :--- | :---: | :--- | :--- | :---: | :--- | :---: |
| **`DQ-01`** | **Thiếu mã GTIN trên thành phẩm (`FERT`)** | Master Data | `stg_mara.mtart`, `stg_marm.meinh`, `stg_mean.ean11` | Với mọi cặp `(matnr, meinh)` thuộc `mtart = 'FERT'` (`PAC`, `CS`): bắt buộc tồn tại dòng `stg_mean` có `ean11 IS NOT NULL AND TRIM(ean11) <> ''`. *(Bỏ qua `mtart = 'ROH'`)* | `CRITICAL` | Chặn nạp `xref_material_gtin` & mọi lô `FERT` liên quan; ghi `dq_exceptions`. | **Ca lỗi #1** *(Thiếu GTIN)* |
| **`DQ-02`** | **Sai chữ số kiểm tra Mod-10 (GTIN / GLN / SSCC)** | Master & HU | `stg_mean.ean11`, `xref_location_gln.gln_13`, `xref_partner_gln.gln_13`, `stg_handling_unit.exidv_sscc` | Chuỗi chỉ chứa chữ số (`^\d+$`), độ dài hợp lệ (`13`/`14` cho GTIN, `13` cho GLN, `18` cho SSCC), và thỏa hàm GS1 Mod-10: `(10 - (SUM(d_i * w_i) % 10)) % 10 == check_digit` (trọng số từ phải sang trái luân phiên `3, 1, 3, 1...`). | `CRITICAL` | Chặn bản ghi mã định danh & giao dịch liên quan; ghi `dq_exceptions`. | **Ca lỗi #2** *(Sai Check-digit)* |
| **`DQ-03`** | **Trùng 1 mã GTIN cho nhiều quy cách/SKU** | Master Data | `stg_mean.matnr`, `stg_mean.meinh`, `stg_mean.ean11` | Chuẩn hóa `gtin_14 = LPAD(TRIM(ean11), 14, '0')`. Kiểm tra `GROUP BY gtin_14 HAVING COUNT(DISTINCT (matnr, meinh)) > 1`. Mỗi `gtin_14` chỉ được ánh xạ **1–1** tới duy nhất 1 cặp `(matnr, meinh)`. | `CRITICAL` | Chặn toàn bộ các cặp `(matnr, meinh)` dùng chung `gtin_14`; ghi `dq_exceptions`. | **Ca lỗi #3** *(1 GTIN gán 2 quy cách)* |
| **`DQ-04`** | **Thiếu mã GLN địa điểm hoặc đối tác** | Master & Transactional | `stg_matdoc.werks`, `lgort`, `umlgo`, `lifnr`, `kunnr` ↔ `xref_location_gln`, `xref_partner_gln` | • Mọi dòng `stg_matdoc`: `lgort IS NOT NULL` và `(werks, lgort)` tồn tại `gln_13` hợp lệ; nếu `bwart = '311'` thì `(werks, umlgo)` cũng phải có `gln_13`.<br>• Nếu `bwart = '101'` gắn PO (`ebeln IS NOT NULL`): `lifnr` phải ánh xạ được `gln_13`.<br>• Nếu `bwart = '601'`: `kunnr` phải ánh xạ được `gln_13`. | `CRITICAL` | Chặn sinh CTE Event tương ứng; ghi `dq_exceptions` với mã lỗi thiếu GLN. | **Ca lỗi #4** *(Thiếu GLN kho/đối tác)* |
| **`DQ-05`** | **Mã lô (`CHARG`) vi phạm chuẩn GS1 AI (10)** | Master & Transactional | `stg_mch1.charg`, `stg_matdoc.charg`, `stg_handling_unit.charg` | Bắt buộc khớp biểu thức chính quy `^[A-Za-z0-9\-]{1,20}$` (độ dài `1..20` ký tự, không khoảng trắng, không ký tự đặc biệt như `@`, `#`, `/`, `*`, tiếng Việt có dấu). | `CRITICAL` | Chặn tạo `can_batches` & mọi CTE gắn lô lỗi; ghi `dq_exceptions`. | **Ca lỗi #5** *(Số lô chứa ký tự đặc biệt / > 20 ký tự)* |
| **`DQ-06`** | **Mâu thuẫn mốc thời gian QA & Hạn sử dụng** | Traceability / QM | `stg_batch_qa.qa_date`, `stg_matdoc.budat` (`101`), `stg_mch1.hsdat`, `stg_mch1.vfdat` | Kiểm tra đồng thời 2 điều kiện:<br>1. `qa_date >= MIN(budat)` của chứng từ nhập kho `bwart = '101'` tương ứng `(matnr, charg)`.<br>2. `vfdat > hsdat` (Hạn sử dụng phải lớn hơn ngày thu hoạch/sản xuất). | `CRITICAL` | Chặn chuyển lô sang `can_batches` & chặn CTE QA/Observation; ghi `dq_exceptions`. | **Ca lỗi #6** *(Ngày QA < ngày nhập kho)* |
| **`DQ-07`** | **Số lượng giao dịch vật tư không dương (`<= 0`)** | Transactional | `stg_matdoc.erfmg`, `stg_handling_unit.pack_qty`, `stg_handling_unit.net_weight_kg` | • Trên `stg_matdoc`: `erfmg IS NOT NULL AND erfmg > 0`.<br>• Trên `stg_handling_unit`: `pack_qty > 0 AND net_weight_kg > 0`. | `CRITICAL` | Chặn dòng `stg_matdoc`/`stg_handling_unit` vào Canonical; ghi `dq_exceptions`. | **Ca lỗi #7** *(Số lượng âm / = 0)* |
| **`DQ-08`** | **Lệnh SX nhập TP (`101`) thiếu NL tiêu hao (`261`)** | Traceability / PP | `stg_afko.aufnr`, `stg_matdoc` (`bwart`, `aufnr`, `charg`) | Với mọi `aufnr` có bản ghi `bwart = '101'` (GR thành phẩm tại `SL02`): bắt buộc `EXISTS (SELECT 1 FROM stg_matdoc m261 WHERE m261.aufnr = m101.aufnr AND m261.bwart = '261' AND m261.charg IS NOT NULL AND TRIM(m261.charg) <> '')`. | `CRITICAL` | Chặn sinh `TRANSFORMATION` CTE & chặn sinh cạnh `can_batch_genealogy` cho toàn bộ lệnh `aufnr` lỗi; ghi `dq_exceptions`. | **Ca lỗi #8** *(Thiếu batch tiêu hao 261 trong lệnh SX)* |
| **`DQ-09`** | **Kiểm soát trạng thái QA & độ ẩm sau sấy (`< 15%`)** | Traceability / QM *(Bonus)* | `stg_batch_qa` (`qa_status`, `puc_code`, `moisture_pct`), `stg_matdoc` (`311`, `261`, `601`) | • Raw Batch (`ROH`) chuyển kho `311` hoặc xuất SX `261` bắt buộc `qa_status = 'PASSED'` và `puc_code IS NOT NULL`.<br>• Finished Batch (`FERT`) xuất giao `601` bắt buộc `qa_status = 'PASSED'` (`CRITICAL`) và `moisture_pct < 15.0` (`CRITICAL` nếu `>= 15.0` theo chuẩn sấy lạnh Thuận Mỹ). | `CRITICAL` | Chặn lô chưa đạt QA hoặc vượt độ ẩm `< 15%` ra khỏi luồng phân phối; ghi `dq_exceptions`. | *Quy tắc mở rộng chuẩn ngành nông sản Ver 3* |
| **`DQ-10`** | **Kiểm toán cân đối khối lượng Lệnh SX (Mass Balance Gate)** | Traceability / PP *(Bonus)* | `stg_afko.process_loss_kg`, `stg_matdoc` (`261`, `101`, `551`), `stg_mara.ntgew` | Với mọi lệnh SX `aufnr` có `order_status = 'TECO'`, quy đổi toàn bộ sang `KG`:<br>`ABS(SUM(input_261_kg) - (SUM(output_101_kg) + SUM(scrap_551_kg) + process_loss_kg)) <= 0.001`. | `CRITICAL` | Chặn xác nhận hoàn tất `TRANSFORMATION` CTE nếu lệch khối lượng > `0.001 kg`; ghi `dq_exceptions`. | *Đảm bảo NFR-05 (Mass Balance sai lệch = 0%)* |
| **`INT-01`** | **Chống gửi trùng sự kiện (`HTTP 409 Conflict`)** | Integration | `can_cte_events.idempotency_key`, `int_audit_log.idempotency_key` | Kiểm tra target-scoped key `{base_idempotency_key}::{target_system}` tại Mock API. Nếu khóa đã tồn tại ở đích → trả về `HTTP 409 Conflict`, tuyệt đối không sinh bản ghi sự kiện mới. | `CONTROLLED` *(Idempotent)* | Adapter ghi nhận `sync_outcome = 'SKIPPED_409'` vào `integration.int_audit_log` và bỏ qua an toàn. | **Ca lỗi #9** *(Trùng Event ID khi gửi API)* |
| **`INT-02`** | **Phục hồi lỗi dịch vụ đích (`HTTP 503` → Retry Queue)** | Integration | `int_retry_queue`, `int_audit_log` | Khi endpoint đích (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) trả `HTTP 503 Service Unavailable` hoặc timeout → Adapter không làm rơi sự kiện, tự động ghi bản ghi `PENDING` vào `int_retry_queue` với `max_retries = 3` và exponential backoff. | `RESILIENT` *(Auto-Retry)* | Ghi `sync_outcome = 'RETRY_503'` vào `int_audit_log`; Worker tự thử lại đến `SUCCEEDED` hoặc chuyển `DEAD_LETTER` nếu quá `max_retries`. | **Ca lỗi #10** *(Endpoint đích báo lỗi dịch vụ 503)* |

---

## 3. Cấu trúc mẫu ghi nhận lỗi vào `governance.dq_exceptions`

Bảng dưới đây minh họa **3 bản ghi ngoại lệ chuẩn** khớp chính xác **11 cột** của `governance.dq_exceptions` (trong `01_Data_Dictionary.md`), sẵn sàng để `src/dq/dq_validator.py` ghi trực tiếp ở Phase 4:

| `exception_id` | `run_id` | `rule_id` | `severity` | `source_table` | `record_key` | `field_name` | `bad_value` | `error_message` | `detected_at` | `resolved_flag` |
| :-: | :--- | :---: | :---: | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| `1001` | `a8f1c2d4-3b91-4e7a-9f12-001122334455` | `DQ-02` | `CRITICAL` | `staging.stg_mean` | `FG-DF-RED-250G\|PAC\|00001` | `ean11` | `8936012340019` | Mã GTIN-13 sai chữ số kiểm tra Mod-10 (chữ số đúng phải là `3`, nhận được `9`). | `2026-12-07T09:05:12+07:00` | `false` |
| `1002` | `a8f1c2d4-3b91-4e7a-9f12-001122334455` | `DQ-06` | `CRITICAL` | `staging.stg_batch_qa` | `RM-DF-RED-FRESH\|RM20261109ERR` | `qa_date` | `2026-10-30` | Ngày kiểm định QA (`2026-10-30`) sớm hơn ngày nhập kho `Mvt 101` (`2026-11-01`). | `2026-12-07T09:05:12+07:00` | `false` |
| `1003` | `a8f1c2d4-3b91-4e7a-9f12-001122334455` | `DQ-08` | `CRITICAL` | `staging.stg_matdoc` | `AUFNR:10000499\|4900009001` | `aufnr` | `10000499` | Lệnh sản xuất `10000499` phát sinh nhập thành phẩm (`101`) nhưng thiếu chứng từ xuất tiêu hao nguyên liệu (`261`) có mã lô hợp lệ. | `2026-12-07T09:05:12+07:00` | `false` |

---

## 4. Định nghĩa công thức DQ Score & KPI cho Power BI Trang 1 (`Data Quality & MDG Health`)

Các KPI chuẩn hóa dưới đây được tính trực tiếp từ bảng Staging, Cross-Reference và `governance.dq_exceptions` (cung cấp qua SQL View cho Power BI Phase 6):

| STT | Tên KPI (Power BI Trang 1) | Công thức tính chuẩn | Ngưỡng mục tiêu (Clean Dataset) |
| :-: | :--- | :--- | :---: |
| **1** | **Overall DQ Pass Rate (%)** | $\frac{\text{Tổng số bản ghi Staging hợp lệ (không có lỗi CRITICAL)}}{\text{Tổng số bản ghi Staging được kiểm tra trong phiên chạy}} \times 100\%$ | `100.0%` *(trên `raw_clean/`)* |
| **2** | **% Valid GTIN (`FERT`)** | $\frac{\text{Số cặp (MATNR, MEINH) thuộc FERT có GTIN hợp lệ DQ-01, DQ-02, DQ-03}}{\text{Tổng số cặp (MATNR, MEINH) thuộc FERT (8 cặp MVP)}} \times 100\%$ | `100.0%` *(8/8 cặp hợp lệ)* |
| **3** | **% Valid GLN (Location & Partner)** | $\frac{\text{Số thực thể Plant/SLoc/NCC/KH có GLN-13 hợp lệ Mod-10}}{\text{Tổng số thực thể địa điểm & đối tác (10 thực thể MVP)}} \times 100\%$ | `100.0%` *(10/10 thực thể hợp lệ)* |
| **4** | **Critical Blocking Exceptions** | `COUNT(exception_id) WHERE severity = 'CRITICAL' AND resolved_flag = false` | `0` *(sau khắc phục)*; `>= 8` *(khi nạp `raw_dirty/`)* |
| **5** | **Exceptions Breakdown** | Phân rã số lượng lỗi theo `rule_id` (`DQ-01`..`DQ-10`) và `source_table` (`stg_mean`, `stg_mch1`, `stg_batch_qa`, `stg_matdoc`...) để Data Steward ưu tiên xử lý điểm nghẽn gốc. | Truy vết 100% nguyên nhân gốc |

---

## 5. Quy ước Idempotency Key đa đích (Target-Scoped Idempotency Key Rule)

Để giải quyết triệt để bài toán 1 sự kiện CTE cần đồng bộ đồng thời ra nhiều hệ thống đích khác nhau (VNPC, Cổng TXNG Quốc gia, Nhãn điện tử) mà **không tự gây xung đột `HTTP 409`** giữa các đích, hệ thống khóa cứng quy ước 2 tầng khóa cho Phase 4 & Phase 5:

1. **Khóa sự kiện chuẩn hóa tại tầng Canonical (`can_cte_events.idempotency_key`):**
   - Định dạng xác định (deterministic): `CTE-{cte_type}-{sap_doc_ref}` (ví dụ: `CTE-RECEIVING-4900001001-2026-0001`, `CTE-TRANSFORMATION-10000451`, `CTE-SHIPPING-80000501`).
   - Bảo đảm chạy lại `event_mapper.py` nhiều lần trên cùng dữ liệu SAP Staging vẫn tạo ra **đúng 1 sự kiện duy nhất** (`ON CONFLICT (idempotency_key) DO NOTHING`).
2. **Khóa đồng bộ theo từng đích tại tầng Integration (`X-Idempotency-Key` header & `int_audit_log`):**
   - Định dạng: **`{base_idempotency_key}::{target_system}`** với `target_system ∈ {VNPC, NATIONAL_TXNG, E_LABEL}` (ví dụ: `CTE-TRANSFORMATION-10000451::NATIONAL_TXNG` và `CTE-TRANSFORMATION-10000451::E_LABEL`).
   - **Lợi ích kiến trúc:**
     - Cùng 1 sự kiện gửi sang `VNPC` và `NATIONAL_TXNG` mang 2 khóa đích khác nhau → không bị chặn nhầm lẫn giữa các cổng đích.
     - Gửi lặp lại sự kiện đó sang **cùng 1 cổng đích** (hoặc khi worker chạy lại sau lỗi mạng) mang y nguyên khóa cũ → Endpoint trả về **`HTTP 409 Conflict`**, chặn trùng lặp tuyệt đối 100%.
