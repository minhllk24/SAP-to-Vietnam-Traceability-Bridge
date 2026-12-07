# RACI GOVERNANCE MATRIX & DATA CLASSIFICATION POLICY

**Mã tài liệu:** `DOC-P2-04`  
**Phiên bản:** 1.0 (Hoàn tất Phase 2 — Data Architecture & Governance)  
**Cơ sở pháp lý:** Luật số 78/2025/QH15 • Nghị định 37/2026/NĐ-CP (Điều 23, 52, 53) • Nghị định 372/2026/NĐ-CP • TCVN 12850:2019  
**Tham chiếu đồng bộ:** [`01_Data_Dictionary.md`](01_Data_Dictionary.md), [`02_ERD_Architecture.md`](02_ERD_Architecture.md), [`03_DQ_Rules_Catalog.md`](03_DQ_Rules_Catalog.md)

---

## 1. Ma trận phân quyền quản trị RACI (Master Data, Traceability & Recall Lifecycle)

> **Quy ước RACI chuẩn doanh nghiệp:**  
> • **`R` (Responsible):** Người trực tiếp thực thi nghiệp vụ/kỹ thuật.  
> • **`A` (Accountable):** Người chịu trách nhiệm giải trình cuối cùng & phê duyệt *(Mỗi hoạt động bắt buộc có **đúng 1 chữ `A`** và **ít nhất 1 chữ `R`**)*.  
> • **`C` (Consulted):** Bên được tham vấn chuyên môn trước khi thực hiện/phê duyệt.  
> • **`I` (Informed):** Bên được thông báo kết quả/trạng thái.

| STT | Hoạt động quản trị & vận hành (Vòng đời SAP → TXNG Quốc gia) | SAP MM/PP Key User | QA Manager | MDG Data Steward | IT Integration Lead | Plant Director / Compliance |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: |
| **1** | Khởi tạo & bảo trì Material Master `MARA`/`MARM`/`MEAN` (gán `GTIN-13` `PAC` & `GTIN-14` `CS` cho `FERT`) | **R** | C | **A** | I | I |
| **2** | Cấp & ánh xạ `GLN-13` (`VN01`, `SL01`, `SL02`, 3 NCC, 4 KH) và khai báo tiền tố `893` trên VNPC | C | I | **R** | C | **A** |
| **3** | Tiếp nhận thanh long tươi tại `SL01` (`MIGO 101`), tạo Raw Batch (`MCH1`) & gắn lô nhà vườn (`LICHA`) | **A / R** | C | I | I | I |
| **4** | Kiểm định chất lượng đầu vào (`SL01`) & thành phẩm (`SL02`) qua `QA32`, cập nhật `AUSP` (`Z_PUC_CODE`, `Z_CERT_STD`, `Z_MOISTURE_PCT < 15%`) | I | **A / R** | C | I | I |
| **5** | Vận hành chuyển kho `311` (`SL01`→`SL02`), mở Lệnh SX (`CO01`/`AFKO` 11 công đoạn), xuất `261`, ghi phế phẩm `551` + bay hơi ẩm, nhập TP `101` & đối soát Mass Balance | **A / R** | C | I | I | I |
| **6** | Đóng thùng `GTIN-14`, xếp Pa-lét sinh Handling Unit `SSCC-18` (`VEKP-EXIDV`) & xuất giao khách (`VL01N`/`VL02N 601`) | **A / R** | I | C | I | I |
| **7** | Giám sát cổng DQ Gate (`governance.dq_exceptions`), phân loại lỗi & điều phối khắc phục dữ liệu rác tại nguồn SAP | **R** | C | **A** | C | I |
| **8** | Vận hành Integration Adapter, kiểm soát `HTTP 409`/`503`, xử lý `int_retry_queue` (`DEAD_LETTER`) & bảo mật Whitelist/Blacklist API | I | I | C | **A / R** | I |
| **9** | Chủ trì Diễn tập thu hồi (Mock Recall), phê duyệt & kích hoạt cảnh báo `POST /recall-alert` lên Nhãn điện tử (NĐ 37 Đ.52–53) | C | **R** | I | **R** | **A** |
| **10** | Kiểm toán tuân thủ lưu trữ dữ liệu Canonical & `int_audit_log` tối thiểu **12 tháng sau HSD** (Điều 52 NĐ 37) và làm việc với cơ quan thanh tra | I | C | C | **R** | **A** |

---

## 2. Chính sách phân loại & bảo mật dữ liệu 3 tầng (Data Classification Policy)

Để giải quyết triệt để **GAP 4 (Integration & Data Privacy Gap)** và tuân thủ **Điều 23, 52, 53 Nghị định 37/2026/NĐ-CP** cùng **Nghị định 372/2026/NĐ-CP**, toàn bộ trường dữ liệu trong hệ thống được phân thành **3 tầng bảo mật nghiêm ngặt**:

### 2.1. Tầng 1 — `PUBLIC` (7 trường công khai bắt buộc — Whitelist cho `/vnpc` & `/e-label`)
- **Đối tượng tiếp cận:** Người tiêu dùng cuối quét mã QR nhãn điện tử, Cổng VNPC (`vnpc.gs1.gov.vn`), Nền tảng Nhãn điện tử NĐ 372.
- **Nguyên tắc kỹ thuật (Strict Whitelist):** Schema **Pydantic** ở Phase 5 áp dụng cấu hình `model_config = ConfigDict(extra="forbid")` — **chỉ các trường nằm trong danh sách Whitelist dưới đây** mới được phép xuất hiện trong JSON payload gửi tới `/vnpc` và `/e-label`:

| Nhóm Điều 23 NĐ 37 | Tên trường JSON Whitelist (Pydantic Public Schema) | Nguồn Canonical | Ghi chú hiển thị |
| :---: | :--- | :--- | :--- |
| **Trường #1** | `product_name`, `pack_spec`, `net_weight_kg` | `stg_mara` → `can_batches` | Tên thành phẩm thanh long sấy & quy cách gói/thùng |
| **Trường #2** | `gtin_14`, `batch_ai10`, `uid_digital_link` | `can_batches`, `int_audit_log` | `GTIN-13/14` chuẩn 14 ký tự + `AI 10` + URL UID GS1 Digital Link |
| **Trường #3** | `producer_name`, `producer_address`, `producer_gln` | `xref_location_gln` (`VN01`) | Tổ hợp Chế biến Thanh long Long Châu — Thuận Mỹ, Tây Ninh (Long An cũ) |
| **Trường #4** | `origin_province`, `puc_codes` *(danh sách PUC nguồn)* | `can_batches` *(qua `WITH RECURSIVE`)* | Xuất xứ Tây Ninh (Long An cũ) + Mã số vùng trồng `Z_PUC_CODE` (hỗ trợ Gộp lô nhiều PUC) |
| **Trường #5** | `manufacture_date` | `can_batches.hsdat` | Ngày sản xuất (`YYYY-MM-DD`) |
| **Trường #6** | `expiry_date` | `can_batches.vfdat` | Hạn sử dụng (`YYYY-MM-DD`) |
| **Trường #7** | `cert_standard`, `moisture_pct`, `process_summary`, `recall_status`, `recall_reason` | `can_batches` | Tiêu chuẩn `VietGAP`/`GlobalGAP`, độ ẩm `< 15%`, công nghệ sấy lạnh & **cờ cảnh báo thu hồi Điều 52–53** |

### 2.2. Tầng 2 — `INTERNAL / REGULATED` (9 trường lưu trữ nội bộ & cung cấp Cơ quan quản lý)
- **Đối tượng tiếp cận:** Ban Giám đốc, QA Manager, MDG Data Steward, IT Integration Team, Cổng TXNG Quốc gia (kênh nghiệp vụ bảo mật) và Cơ quan quản lý/thanh tra khi có yêu cầu.
- **Phạm vi dữ liệu:** Gồm **7 trường Public ở trên + 2 nhóm trường truy xuất chuyên sâu**:
  - **Nhóm #8:** Lịch sử 5 sự kiện CTE (`can_cte_events`, `can_cte_event_items`), đồ thị phả hệ lô N–N (`can_batch_genealogy` với `allocation_ratio` và `allocated_*_kg`), kết quả QA chi tiết (`qa_date`, `qa_status`, `brix_deg`), và báo cáo đối soát **Mass Balance** (`0.00%` sai lệch).
  - **Nhóm #9:** Định danh đối tác chuỗi cung ứng (`supplier_gln`, `customer_gln`), chứng từ SAP tham chiếu (`ebeln`, `aufnr`, `vbeln`, `mblnr`), phân cấp Pa-lét **`sscc_18`** (`can_handling_units`), nhật ký ngoại lệ `dq_exceptions` và **`int_audit_log`**.
- **Chính sách lưu trữ (Retention Policy — Điều 52 NĐ 37):**
  - Toàn bộ bảng `canonical.*` và `integration.int_audit_log` áp dụng cơ chế **Append-Only** (không xóa cứng giao dịch lịch sử).
  - Bắt buộc lưu trữ tối thiểu tới mốc **`retention_until_date = expiry_date + 12 months`**.

### 2.3. Tầng 3 — `RESTRICTED` (Dữ liệu nhạy cảm thương mại — Blacklist cấm công khai tuyệt đối)
- **Đối tượng tiếp cận:** Chỉ lưu nội bộ trong hệ thống ERP/Staging (`stg_ekko`, `stg_likp`) hoặc môi trường cục bộ (`.env`); **cấm tuyệt đối** truyền sang bất kỳ API TXNG nào (`/vnpc`, `/national-txng`, `/e-label`).
- **Danh sách trường Blacklist bắt buộc lọc bỏ & kiểm thử tự động (Phase 5 & Phase 7):**
  1. `unit_price_vnd` (`stg_ekko` — giá mua nguyên liệu từ nhà vườn/HTX).
  2. `contract_value_vnd` (`stg_likp` — giá trị hợp đồng giao hàng cho khách hàng/nhà phân phối).
  3. Biên lợi nhuận, chiết khấu, điều khoản thương mại / thanh toán B2B.
  4. Danh sách khách hàng B2B (`customer_gln`, `kunnr`, `vbeln`) và mã Pa-lét nội bộ (`sscc_18`) **cấm hiển thị** trên payload công khai gửi người tiêu dùng (`/vnpc`, `/e-label`).
  5. Thông tin xác thực & hạ tầng (`POSTGRES_PASSWORD`, chuỗi kết nối DB trong `.env`, API keys — chặn lên Git qua `.gitignore`).
- **Cơ chế kiểm chứng bắt buộc:** Bộ test tự động `pytest` ở Phase 5 & 7 sẽ assert trực tiếp trên JSON response/request của `/vnpc` và `/e-label` rằng `set(BLACKLIST_FIELDS).isdisjoint(payload_keys)` luôn đúng `100%` và Pydantic `extra="forbid"` ném `ValidationError` ngay nếu vô tình truyền bất kỳ trường Blacklist nào vào model Public.

---

## 3. Quy trình xử lý ngoại lệ DQ (5-Step Exception Remediation Workflow)

Khi `dq_validator.py` phát hiện bản ghi vi phạm quy tắc `DQ-01`..`DQ-10`, quy trình khắc phục khép kín được thực hiện theo **5 bước chuẩn SAP MDG** (tuyệt đối không sửa tay trực tiếp trên bảng `canonical`):

```text
[1. Phát hiện & Chặn] --> [2. Cảnh báo Steward] --> [3. Sửa tại nguồn SAP] --> [4. Tái đồng bộ Idempotent] --> [5. Đóng lỗi & Cập nhật KPI]
```

1. **Bước 1 — Phát hiện & Chặn tự động (Detect & Quarantine):** `dq_validator.py` chặn bản ghi vi phạm `CRITICAL`, ngăn không cho tạo bản ghi trong `canonical.*`, đồng thời ghi chi tiết `rule_id`, `source_table`, `record_key`, `bad_value`, `error_message` vào `governance.dq_exceptions` (`resolved_flag = false`).
2. **Bước 2 — Cảnh báo & Phân tuyến (Alert & Triage):** Power BI Trang 1 (*Data Quality & MDG Health*) hiển thị số lượng lỗi theo `rule_id` và bảng nguồn; **MDG Data Steward** phân loại nguyên nhân gốc và chuyển yêu cầu xử lý đúng chủ sở hữu dữ liệu (Master Data → MM/MDG; QA Date/Moisture → QA Manager; Lệnh SX/SLoc → PP/WM Key User).
3. **Bước 3 — Khắc phục tại nguồn SAP (Source Remediation):** Chủ sở hữu chỉnh sửa trực tiếp dữ liệu trên hệ thống nguồn SAP (`MM02` sửa GTIN `MEAN`, `MSC2N`/`QA32` chỉnh ngày QA/phân loại lô, `MIGO` bổ sung chứng từ `261` còn thiếu hoặc điều chỉnh kho `LGORT`), tuân thủ nguyên tắc *"sửa 1 lần tại nguồn"*.
4. **Bước 4 — Tái đồng bộ an toàn không trùng lặp (Idempotent Re-run):** Chạy lại pipeline Staging → DQ Gate → Event Mapper → Integration Adapter. Các bản ghi đã đồng bộ thành công trước đó giữ nguyên khóa `idempotency_key` (không tạo sự kiện trùng nhờ `ON CONFLICT DO NOTHING` và cơ chế `HTTP 409`); chỉ bản ghi vừa được sửa sạch mới đi vào `canonical` và đẩy sang Cổng đích.
5. **Bước 5 — Đóng ngoại lệ & Cập nhật DQ Score (Close & Verify):** Hệ thống đánh dấu `resolved_flag = true` cho các bản ghi đã vượt qua kiểm tra ở phiên chạy mới; Power BI Trang 1 tự động cập nhật **Overall DQ Pass Rate** tăng về `100%`.

---

## 4. Quy chế quản trị thu hồi & Cảnh báo nhãn điện tử (Mock Recall Governance — Điều 52, 53 NĐ 37)

Để đảm bảo doanh nghiệp đáp ứng yêu cầu diễn tập định kỳ của **TCVN 12850:2019** và nghĩa vụ cảnh báo thu hồi trên nhãn điện tử theo **Điều 52, 53 Nghị định 37/2026/NĐ-CP**, quy chế quản trị thu hồi chốt cứng 4 tiêu chuẩn sau:

1. **SLA Thời gian khoanh vùng (Traceability Response SLA):**
   - Trong vòng **dưới 5 phút** kể từ khi tiếp nhận mã lô nghi lỗi (Raw Batch hoặc Finished Batch), **QA Manager** phải truy xuất xong từ SQL View (`WITH RECURSIVE`) hoặc Power BI Trang 3 (*Interactive Batch Recall Simulator*):
     - **Chiều ngược (Backward):** 100% lô nguyên liệu đầu vào, Nhà cung cấp (`GLN`), **Mã số vùng trồng (`Z_PUC_CODE`)**, chứng nhận `Z_CERT_STD` và kết quả QA (`QA32`).
     - **Chiều xuôi (Forward):** 100% lô thành phẩm bị ảnh hưởng (bao gồm nhánh **Tách lô** & **Gộp lô**), lượng tồn kho cần phong tỏa ngay tại `SL02`, danh sách **Khách hàng (`GLN`)**, lệnh giao hàng (`VBELN`) và mã **Pa-lét `SSCC-18`** đã xuất.
     - **Cân đối khối lượng (Mass Balance Verification):** Xác nhận `Tổng sản xuất = Tồn kho SL02 + Đã giao khách + Phế phẩm/Hao hụt` đạt **đủ 100% (sai lệch = `0.00%`)**.
2. **Thẩm quyền phê duyệt kích hoạt cảnh báo thu hồi:**
   - **QA Manager** lập hồ sơ khoanh vùng và đề xuất mức độ thu hồi.
   - **Plant Director / Compliance (`A`)** là cấp duy nhất có thẩm quyền phê duyệt chính thức lệnh thu hồi.
   - Ngay sau khi phê duyệt, **QA Manager** phối hợp **IT Integration Lead** kích hoạt API **`POST /recall-alert`** đồng bộ trạng thái thu hồi lên Nhãn điện tử NĐ 372 (và phong tỏa tồn kho `SL02` trên SAP).
3. **Nội dung bắt buộc hiển thị trên Nhãn điện tử khi `recall_status = 'RECALLED'` (Điều 53 NĐ 37):**
   - Cờ cảnh báo nổi bật: `recall_status = "RECALLED"`.
   - Thông tin nhận diện lô thu hồi: `product_name`, `gtin_14`, `batch_ai10`, `manufacture_date`, `expiry_date`, `uid_digital_link`.
   - Lý do thu hồi (`recall_reason`), thời điểm phát cảnh báo (`recalled_at`) và hướng dẫn người tiêu dùng ngừng sử dụng / liên hệ điểm thu hồi của Tổ hợp Thuận Mỹ.
4. **Hồ sơ lưu trữ & Kiểm toán sau diễn tập:**
   - Toàn bộ lượt gọi `POST /recall-alert` được lưu append-only vào `integration.int_audit_log` tối thiểu **12 tháng sau HSD**.
   - Kết quả diễn tập được đóng gói thành **Biên bản diễn tập thu hồi (`docs/phase7_testing/Mock_Recall_Drill_Report.md`)** làm bằng chứng đánh giá sự phù hợp TCVN 12850 ở Phase 7.
