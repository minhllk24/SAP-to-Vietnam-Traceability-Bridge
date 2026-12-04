# BUSINESS REQUIREMENT DOCUMENT (BRD) & USE CASES MATRIX

**Mã tài liệu:** `DOC-P1-05`  
**Phiên bản:** 1.0 (Hoàn tất Phase 1 — Discovery & Business Analysis)  
**Phạm vi:** Tổ hợp Chế biến Thanh long Long Châu — Plant `VN01` (`SL01` & `SL02`), xã Thuận Mỹ, huyện Châu Thành, tỉnh Long An  
**Chuẩn thiết kế:** SAP Functional Specification / Interface WRICEF & Clean Core Side-by-Side Architecture

---

## 1. Mục tiêu nghiệp vụ & Các bên liên quan (Business Objectives & Stakeholders)

### 1.1. Mục tiêu nghiệp vụ cốt lõi
Xây dựng lớp trung gian **SAP-to-Vietnam Traceability Bridge** giúp doanh nghiệp chế biến thanh long sấy vận hành trên **SAP S/4HANA** đáp ứng trọn vẹn hành lang pháp lý **Luật 78/2025/QH15**, **Nghị định 37/2026/NĐ-CP**, **Nghị định 372/2026/NĐ-CP** và **TCVN 12850/13274/13275** mà **không tùy biến xâm lấn lõi ERP (Clean Core)**:
1. Loại bỏ 100% dữ liệu chủ/giao dịch lỗi trước khi đồng bộ ra Cổng quốc gia.
2. Truy xuất phả hệ lô hai chiều (**Backward & Forward**) và đối soát **Mass Balance sai lệch = 0%** trong vòng vài giây khi có sự cố thu hồi.
3. Đảm bảo tích hợp an toàn, chống trùng lặp (`Idempotency`), tự phục hồi (`Retry Queue`), tách sạch dữ liệu công khai và dữ liệu nhạy cảm thương mại.

### 1.2. Danh sách các bên liên quan (6 Nhóm Stakeholders)

| STT | Nhóm Stakeholder | Vai trò trong doanh nghiệp / chuỗi cung ứng | Nhu cầu thông tin & Đầu ra mong đợi |
| :-: | :--- | :--- | :--- |
| **1** | **Ban Giám đốc (Executive / Plant Director)** | Ra quyết định quản trị rủi ro, tuân thủ pháp lý & phê duyệt lệnh thu hồi | Dashboard tổng quan tuân thủ TXNG, mức độ sẵn sàng thu hồi, kiểm soát rủi ro pháp lý NĐ 37/372 mà không phát sinh chi phí license ERP bổ sung. |
| **2** | **QA Manager (Quản lý Chất lượng)** | Giám sát kiểm định đầu vào (`SL01`), độ ẩm sấy lạnh `< 15%` (`SL02`) và chủ trì Mock Recall | Truy ngược nguồn gốc đến từng **Mã số vùng trồng (`Z_PUC_CODE`)**, khoanh vùng 100% lô/khách hàng bị ảnh hưởng, chứng minh **Mass Balance = 0%**, kích hoạt cảnh báo thu hồi lên Nhãn điện tử. |
| **3** | **SAP MM / PP Key Users** | Vận hành PO (`ME21N`), kho (`MIGO 101/311/261/551/601`), Lệnh SX (`CO01`), đóng gói Pa-lét (`HU`) & giao hàng (`VL01N/VL02N`) | Tiếp tục thao tác chuẩn trên SAP S/4HANA ("nhập một lần tại nguồn"), không phải nhập liệu thủ công lại lên Cổng TXNG quốc gia hay VNPC. |
| **4** | **MDG Data Steward** | Quản trị dữ liệu chủ (`MARA/MEAN`, `GLN`, `Batch AI 10`) & xử lý ngoại lệ chất lượng dữ liệu | Theo dõi chỉ số **DQ Score** trên Power BI, nhận danh sách lỗi tức thì từ `dq_exceptions` kèm mã quy tắc vi phạm để khắc phục tại nguồn. |
| **5** | **IT Integration Team** | Vận hành lớp Bridge, giám sát API đồng bộ, xử lý sự cố đường truyền & kiểm toán hệ thống | Giám sát tỷ lệ đồng bộ thành công/thất bại, kiểm soát `HTTP 409`/`503`, cơ chế `Retry Queue` tự động và nhật ký `integration_audit_log` lưu ≥ 12 tháng sau HSD. |
| **6** | **Cơ quan quản lý & Người tiêu dùng** | Cơ quan thanh tra chất lượng/ATTP & Khách hàng cuối quét mã QR nhãn điện tử | Người tiêu dùng xem minh bạch **7 trường công khai** & cảnh báo thu hồi trên Nhãn điện tử; Cơ quan quản lý truy xuất đủ **9 trường lưu trữ** & lịch sử CTE/KDE khi thanh tra. |

---

## 2. Yêu cầu chức năng (Functional Requirements — `FR-01` đến `FR-12`)

| Mã FR | Mô tả yêu cầu chức năng | Khối kiến trúc | Giải quyết GAP |
| :---: | :--- | :---: | :---: |
| **`FR-01`** | **Ánh xạ Master Data SAP ↔ GS1:** Chuẩn hóa ánh xạ `MARA`/`MARM`/`MEAN` → chuỗi **GTIN-14** (left-pad `0` cho GTIN-13 gói 250g/500g, giữ 14 số cho GTIN-14 thùng 20 gói), `Plant`/`SLoc`/`BP` (`VN01`, `SL01`, `SL02`, 3 NCC, 4 KH) → **GLN-13**, và `MCH1-CHARG` → **GS1 AI (10)** ≤ 20 ký tự. | Khối 1 & 2 | GAP 1, GAP 3 |
| **`FR-02`** | **Quản trị Handling Unit `SSCC-18` động:** Sinh và quản lý mã **SSCC-18** (**GS1 AI 00**, hợp lệ Mod-10) ở tầng giao dịch (`VEKP-EXIDV`) cho từng Pa-lét đóng gói tại `SL02`, liên kết Parent–Child xuống Thùng (`GTIN-14`) và Lô thành phẩm (`GTIN-13` + `Batch`), tách biệt hoàn toàn khỏi Material Master. | Khối 1 & 2 | GAP 1, GAP 3 |
| **`FR-03`** | **Cổng kiểm soát chất lượng dữ liệu (Data Quality Gate):** Thực thi tự động **8–10 quy tắc DQ** (thiếu GTIN, sai Check-digit Mod-10, 1 GTIN gán 2 quy cách, thiếu GLN kho/đối tác, mã lô chứa ký tự đặc biệt hoặc > 20 ký tự, `qa_date < gr_date`, số lượng ≤ 0, lệnh SX thiếu `261` tiêu hao); tự động chặn **100%** bản ghi vi phạm vào `dq_exceptions`, không cho lọt vào Canonical DB. | Khối 2 | GAP 5 |
| **`FR-04`** | **Bộ chuyển đổi sự kiện (CTE Event Mapper):** Chuyển hóa chứng từ `MATDOC` (`101`, `311`, `261`, `551`, `601`), `AUSP` (`Z_PUC_CODE`, `Z_CERT_STD`, `Z_MOISTURE_PCT`) và `VEKP` thành đủ **5 loại CTE** (`Receiving`, `QA/Observation`, `Transformation`, `Packing/Aggregation & Transfer`, `Shipping`) kèm đủ 5 chiều **KDE**; gom `261 + 551 + Process Loss + 101` theo khóa `AUFNR` thành 1 `Transformation CTE`. | Khối 3 | GAP 2 |
| **`FR-05`** | **Đồ thị phả hệ lô hai chiều N–N (Batch Genealogy):** Xây dựng truy vấn đệ quy **`WITH RECURSIVE`** trên PostgreSQL hỗ trợ cả **Backward Tracing** (Thành phẩm → Lệnh SX → Nguyên liệu → Nhà vườn/PUC/QA) và **Forward Tracking** (Nguyên liệu → Lệnh SX → Thành phẩm → Pa-lét SSCC → Khách hàng), xử lý chính xác cả **Tách lô (1→N)** và **Gộp lô (N→1)** trong 1 truy vấn. | Khối 3 | GAP 2, GAP 5 |
| **`FR-06`** | **Kiểm toán cân đối khối lượng (Mass Balance):** Tự động đối soát 2 chặng bằng đơn vị quy đổi `KG` trên 2 nguyên liệu chính (thanh long ruột đỏ/trắng):<br>• *Chặng Sản xuất:* `Input (261) = Output TP (101) + Phế phẩm vật lý (551) + Bay hơi ẩm (Process Loss)`<br>• *Chặng Thành phẩm:* `Sản lượng TP (101) = Tồn kho SL02 + Đã giao (601) + Hủy/Hao hụt TP (551)`<br>Cảnh báo ngay nếu sai lệch khác `0%`. | Khối 3 | GAP 5 |
| **`FR-07`** | **Phân tách dữ liệu Công khai vs. Nội bộ / Nhạy cảm:** Sinh đúng 2 lớp payload từ Canonical DB: **Payload Công khai (7 trường Điều 23 NĐ 37)** cho VNPC/Nhãn điện tử và **Payload Nghiệp vụ (9 trường)** cho Cổng TXNG/Cơ quan quản lý; lọc sạch 100% trường nhạy cảm thương mại (giá mua, giá bán, biên lợi nhuận, hợp đồng). | Khối 2 & 4 | GAP 4 |
| **`FR-08`** | **Đồng bộ 3 hệ thống đích giả lập (Mock National Platform):** Xây dựng FastAPI Mock Endpoints mô phỏng: (1) **VNPC** (nhận 7 trường công khai), (2) **Cổng TXNG Quốc gia** (nhận 5 CTE/KDE và cấp URL **UID chuẩn GS1 Digital Link**), và (3) **Nhãn điện tử NĐ 372** (nhận trạng thái công bố & cảnh báo thu hồi). | Khối 4 | GAP 3, GAP 4 |
| **`FR-09`** | **Kiểm soát chống trùng lặp (Idempotency):** Integration Adapter sinh khóa **`Idempotency Key`** duy nhất theo từng sự kiện/chứng từ SAP; nếu gửi lặp cùng khóa, endpoint trả về **`HTTP 409 Conflict`**, adapter ghi nhận `Idempotency Skip` vào Audit Log và tuyệt đối không tạo bản ghi trùng lặp. | Khối 4 | GAP 4, GAP 5 |
| **`FR-10`** | **Hàng đợi thử lại (Retry Queue) & Audit Log:** Khi endpoint đích trả về **`HTTP 503 Service Unavailable`**, adapter tự động đưa bản ghi vào `retry_queue` và tái đồng bộ thành công khi dịch vụ phục hồi; mọi lượt gọi API (thành công/trùng/lỗi/retry) đều được ghi vết vào `integration_audit_log`. | Khối 4 | GAP 4, GAP 5 |
| **`FR-11`** | **Diễn tập thu hồi & Cảnh báo nhãn điện tử (Mock Recall):** Cho phép nhập mã 1 lô nguyên liệu hoặc thành phẩm nghi lỗi → tự động truy ngược/truy xuôi khoanh vùng 100% số lượng tồn kho, khách hàng (`GLN`), Pa-lét (`SSCC`) → kích hoạt API `POST /recall-alert` cập nhật cảnh báo thu hồi trực tiếp lên Nhãn điện tử (Điều 52–53 NĐ 37). | Khối 3 & 4 | GAP 5 |
| **`FR-12`** | **Dashboard phân tích quản trị (Power BI 4 trang):** Kết nối Star Schema trực tiếp vào các View PostgreSQL phục vụ 4 trang: (1) *Data Quality & MDG Health*, (2) *Traceability Overview*, (3) *Interactive Batch Recall Simulator*, và (4) *Integration Monitoring*. | Khối 4 | GAP 5 |

---

## 3. Yêu cầu phi chức năng (Non-Functional Requirements — `NFR-01` đến `NFR-06`)

| Mã NFR | Thuộc tính chất lượng | Yêu cầu định lượng & Tiêu chuẩn bắt buộc |
| :---: | :--- | :--- |
| **`NFR-01`** | **Tính bất biến & Chống trùng lặp (`Idempotency`)** | Gửi lặp lại cùng 1 sự kiện CTE `N` lần (`N >= 2`) chỉ tạo đúng **1 bản ghi** tại Cổng đích; mọi lần gửi lặp phải trả `HTTP 409` và được ghi log kiểm chứng. |
| **`NFR-02`** | **Khả năng phục hồi (`Resilience / Auto-Retry`)** | 100% giao dịch thất bại tạm thời do `HTTP 503` được giữ nguyên vẹn trong `retry_queue` (không mất sự kiện) và tự đồng bộ thành công về trạng thái `200/201` khi endpoint đích phục hồi. |
| **`NFR-03`** | **Thời hạn lưu trữ pháp lý (`Retention Policy`)** | Mọi bản ghi Canonical CTE, Batch Genealogy và `integration_audit_log` phải gắn trường `retention_until_date >= expiry_date + 12 months` theo đúng **Điều 52 NĐ 37/2026/NĐ-CP** (chỉ cho phép append-only, không xóa cứng). |
| **`NFR-04`** | **Bảo mật & Phân tách dữ liệu (`Data Privacy`)** | 0% trường nhạy cảm thương mại (giá, lợi nhuận, hợp đồng, danh sách khách hàng B2B) xuất hiện trong JSON payload gửi tới VNPC hoặc Nhãn điện tử công khai; không commit thông tin xác thực (`.env`) lên Git. |
| **`NFR-05`** | **Độ chính xác kế toán vật tư (`Mass Balance Accuracy`)** | Sai lệch cân đối khối lượng (**Mass Balance Variance**) trên toàn bộ tập dữ liệu sạch ở cả chặng Sản xuất và chặng Thành phẩm phải đạt **chính xác `0.00%`**. |
| **`NFR-06`** | **Khả năng tái lập môi trường (`Reproducibility`)** | Người đánh giá kỹ thuật có thể clone repository, dựng PostgreSQL 16 bằng `docker compose up -d`, nạp dữ liệu bằng 1 lệnh seed và chạy toàn bộ bộ kiểm thử `pytest` trong **dưới 10 phút** với chi phí **0 VNĐ**. |

---

## 4. Ma trận 4 kịch bản Demo cốt lõi (Use Cases Matrix — `UC-01` đến `UC-04`)

### `UC-01` — Luồng chuẩn End-to-End & Phả hệ lô N–N (Happy Path & Genealogy)
| Thuộc tính | Nội dung chi tiết |
| :--- | :--- |
| **Actor** | SAP MM/PP/QM Key Users, QA Manager |
| **Preconditions** | PostgreSQL 16 đang chạy; bảng Staging đã nạp tập dữ liệu sạch `data/raw_clean/` (3 NCC, `VN01`/`SL01`/`SL02`, 4 KH, 2 NL tươi, 4 SKU/quy cách đóng gói, 5 Raw Batches, 4 Production Orders → 6 Finished Batches). |
| **Main Flow** | 1. Nạp dữ liệu Staging qua DQ Gate (100% bản ghi sạch đạt `PASS`).<br>2. Event Mapper chuyển đổi tự động 5 loại CTE: nhập kho `101` tại `SL01` → QA `QA32` (gắn `Z_PUC_CODE`, `Z_CERT_STD`) → chuyển kho `311` sang `SL02` → 4 Lệnh sản xuất (`AUFNR`) gom `261` + `551` + bay hơi ẩm + `101` (phủ đủ **Tách lô 1→N** và **Gộp lô N→1**) → QA độ ẩm `< 15%` → đóng thùng `GTIN-14` & xếp Pa-lét sinh `SSCC-18` → xuất giao `601` cho 4 khách hàng.<br>3. Thực thi 1 truy vấn SQL `WITH RECURSIVE` cho **Backward Tracing** (từ 1 lô thành phẩm về các lô nguyên liệu/nhà vườn) và **Forward Tracking** (từ 1 lô nguyên liệu ra các lô thành phẩm/khách hàng).<br>4. Chạy View đối soát **Mass Balance**. |
| **Alternative / Exception Flow** | Nếu phát sinh lô nguyên liệu bị QA đánh `FAILED` tại `SL01`, hệ thống không sinh giao dịch chuyển kho `311` sang `SL02` và giữ lô ở trạng thái `Blocked`. |
| **Expected Output & Acceptance Criteria** | • Sinh đủ 5 loại CTE/KDE trong Canonical DB với `0` bản ghi lỗi.<br>• Truy vấn Backward & Forward trả về chính xác 100% quan hệ N–N (bao gồm cả lệnh Tách lô và Gộp lô) trong **1 câu truy vấn SQL**.<br>• Tổng khối lượng cân đối ở cả 2 chặng có sai lệch **= `0.00%`**. |

---

### `UC-02` — Kiểm soát chất lượng dữ liệu chủ & giao dịch (Data Quality Gate)
| Thuộc tính | Nội dung chi tiết |
| :--- | :--- |
| **Actor** | MDG Data Steward |
| **Preconditions** | Tập dữ liệu cài cắm lỗi `data/raw_dirty/` đã được nạp vào bảng Staging, chứa tối thiểu **10 kịch bản vi phạm**: (1) thiếu GTIN, (2) sai Check-digit Mod-10, (3) 1 GTIN gán trùng 2 quy cách, (4) thiếu GLN kho, (5) mã lô chứa ký tự đặc biệt/sai AI 10, (6) `qa_date < gr_date`, (7) số lượng âm, (8) lệnh SX thiếu `261` tiêu hao, cùng 2 kịch bản tích hợp (`409` trùng Event ID, `503` lỗi dịch vụ — kiểm chứng ở `UC-03`). |
| **Main Flow** | 1. Kích hoạt `dq_validator.py` quét toàn bộ dữ liệu Staging.<br>2. Bộ quy tắc DQ kiểm tra từng bản ghi Master Data (`MARA/MEAN`, `GLN`, `MCH1`) và Transactional Data (`MATDOC`, `AUSP`).<br>3. Mọi bản ghi vi phạm bị chặn lại ngay tại DQ Gate, ghi chi tiết `rule_id`, `severity`, `record_key`, `error_message`, `detected_at` vào bảng `dq_exceptions`.<br>4. Chỉ các bản ghi hợp lệ mới được phép đi tiếp sang tầng Canonical.<br>5. Mở Power BI Trang 1 (*Data Quality & MDG Health*) kiểm tra tỷ lệ `% Valid GTIN`, `% Valid GLN`, và biểu đồ phân bổ lỗi theo quy tắc. |
| **Alternative / Exception Flow** | Sau khi Data Steward sửa dữ liệu gốc và chạy lại pipeline, các bản ghi đã khắc phục chuyển sang `PASS` và đi vào Canonical DB mà không làm trùng các bản ghi đã xử lý trước đó. |
| **Expected Output & Acceptance Criteria** | • **100%** bản ghi lỗi dữ liệu trong `raw_dirty/` bị chặn tự động (0 bản ghi rác lọt vào Canonical DB).<br>• Bảng `dq_exceptions` ghi nhận đủ mã quy tắc và lý do lỗi cho từng ca vi phạm.<br>• Power BI Trang 1 cập nhật đúng **DQ Score** theo thời gian thực khi refresh. |

---

### `UC-03` — Tích hợp chịu lỗi với Nền tảng Quốc gia (Integration Failover — 409 & 503)
| Thuộc tính | Nội dung chi tiết |
| :--- | :--- |
| **Actor** | IT Integration Team / Integration Adapter Client |
| **Preconditions** | Dịch vụ Mock FastAPI (`mock_national_api.py`) đang chạy local với 3 nhóm endpoint: VNPC, Cổng TXNG Quốc gia, Nhãn điện tử NĐ 372; Canonical DB đã có dữ liệu CTE sạch. |
| **Main Flow** | 1. **Đồng bộ thành công:** Adapter tạo `Idempotency Key`, lọc trường nhạy cảm và gửi payload lên VNPC (7 trường) và Cổng TXNG (CTE/KDE) → nhận `HTTP 201` kèm URL **UID chuẩn GS1 Digital Link** → lưu vào `integration_audit_log`.<br>2. **Kiểm thử chống trùng lặp (`HTTP 409`):** Gửi lặp lại chính xác cùng 1 sự kiện CTE với cùng `Idempotency Key` → Mock API trả về `HTTP 409 Conflict` → Adapter ghi nhận `SKIPPED_DUPLICATE`, không tạo bản ghi mới.<br>3. **Kiểm thử chịu lỗi dịch vụ (`HTTP 503` & Retry):** Bật chế độ giả lập gián đoạn dịch vụ (`503`) trên Mock API → Adapter gửi sự kiện mới, nhận `HTTP 503` → tự động đưa vào `retry_queue` và ghi Audit Log.<br>4. Tắt chế độ lỗi `503` và chạy bộ xử lý `retry_queue` → các sự kiện đang chờ được đồng bộ lại thành công (`HTTP 201`) và nhận mã UID. |
| **Alternative / Exception Flow** | Nếu một bản ghi vượt quá số lần retry tối đa (`max_retries`), chuyển trạng thái sang `DEAD_LETTER` và cảnh báo vận hành IT trên Power BI Trang 4 (*Integration Monitoring*). |
| **Expected Output & Acceptance Criteria** | • Nhận được URL mã **UID GS1 Digital Link** hợp lệ cho mọi lô đồng bộ thành công.<br>• Gửi trùng `100%` bị chặn qua `HTTP 409`, số lượng sự kiện tại đích không tăng.<br>• `100%` giao dịch gặp `HTTP 503` được phục hồi thành công qua `retry_queue`.<br>• Kiểm chứng JSON payload gửi ra VNPC/Nhãn điện tử chứa **0** trường nhạy cảm thương mại. |

---

### `UC-04` — Diễn tập thu hồi giả định & Cảnh báo nhãn điện tử (Mock Recall Drill)
| Thuộc tính | Nội dung chi tiết |
| :--- | :--- |
| **Actor** | QA Manager, Ban Giám đốc, Cơ quan quản lý (giả lập) |
| **Preconditions** | Dữ liệu `UC-01` đã đồng bộ xong lên Mock National Platform và có mã UID trên Nhãn điện tử; Power BI Trang 3 (*Interactive Batch Recall Simulator*) đã kết nối tới các View phả hệ. |
| **Main Flow** | 1. Giả định phát hiện 1 lô thành phẩm (hoặc 1 lô nguyên liệu đầu vào) vi phạm chỉ tiêu chất lượng/ATTP.<br>2. **Truy ngược (Backward Tracing):** Từ lô sự cố truy ngược ra toàn bộ Raw Batch đầu vào, Nhà cung cấp (`GLN`), **Mã số vùng trồng (`Z_PUC_CODE`)**, chứng nhận `Z_CERT_STD` và biên bản QA (`QA32`).<br>3. **Truy xuôi (Forward Tracking):** Từ lô nguyên liệu gốc truy xuôi ra toàn bộ các lô thành phẩm liên quan (kể cả nhánh **Tách lô / Gộp lô**), số lượng đang tồn tại kho `SL02`, danh sách **Khách hàng (`GLN`)**, chứng từ giao hàng (`LIKP`) và mã **Pa-lét `SSCC-18`** đã xuất.<br>4. **Đối soát Mass Balance:** Xác nhận `Tổng sản xuất = Tồn kho SL02 + Đã giao khách + Hao hụt/Phế phẩm` đạt **100%** (không thất lạc 1 kg nào).<br>5. **Kích hoạt cảnh báo thu hồi:** Gọi API `POST /recall-alert` (Điều 52–53 NĐ 37) cập nhật trạng thái `RECALLED` + lý do thu hồi lên Nhãn điện tử NĐ 372; kiểm chứng bằng truy vấn `GET` nhãn điện tử.<br>6. Xuất **Biên bản diễn tập thu hồi (`Mock_Recall_Drill_Report.md`)** theo chuẩn TCVN 12850. |
| **Alternative / Exception Flow** | Nếu lô sự cố vẫn còn 100% tồn kho tại `SL02` (chưa phát sinh `Mvt 601`), hệ thống ghi nhận danh sách khách hàng ảnh hưởng = `0` và chỉ thực hiện phong tỏa nội bộ (`Blocked Stock`). |
| **Expected Output & Acceptance Criteria** | • Khoanh vùng chính xác **100%** danh sách sản phẩm, khách hàng (`GLN`) và Pa-lét (`SSCC-18`) cần thu hồi trên cả SQL và Power BI Slicer Trang 3.<br>• Đối soát **Mass Balance đạt 100%** (sai lệch = `0%`).<br>• Nhãn điện tử hiển thị ngay cờ cảnh báo thu hồi (`RECALLED`) và ghi vết đầy đủ vào `integration_audit_log`. |

---

## 5. Ma trận truy vết yêu cầu (Requirements Traceability Matrix — RTM)

| Mã Yêu cầu | Nhóm | Khoảng trống giải quyết (5 Gaps) | Kịch bản kiểm chứng (Use Case) | Phase triển khai chính | Tiêu chí kiểm chứng (Verification Method) |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **`FR-01`** | Functional | GAP 1, GAP 3 | `UC-01`, `UC-02` | Phase 2, 3, 4 | Cross-Ref SQL & `master_mapper.py` chuẩn hóa 100% GTIN-14, GLN-13, AI 10 |
| **`FR-02`** | Functional | GAP 1, GAP 3 | `UC-01`, `UC-04` | Phase 2, 3, 4 | Bảng `stg_handling_unit` & Aggregation CTE sinh đúng SSCC-18 theo từng Pa-lét |
| **`FR-03`** | Functional | GAP 5 | `UC-02` | Phase 2, 4, 7 | `pytest` xác nhận chặn 100% lỗi `raw_dirty/` vào `dq_exceptions` |
| **`FR-04`** | Functional | GAP 2 | `UC-01` | Phase 4, 7 | `event_mapper.py` sinh đủ 5 CTE + 5W KDE từ `MATDOC`/`AUSP`/`VEKP` |
| **`FR-05`** | Functional | GAP 2, GAP 5 | `UC-01`, `UC-04` | Phase 4, 7 | 1 truy vấn `WITH RECURSIVE` giải đúng 100% cây N–N (Tách lô & Gộp lô) |
| **`FR-06`** | Functional | GAP 5 | `UC-01`, `UC-04` | Phase 3, 4, 7 | View Mass Balance trả về sai lệch `= 0.00%` ở cả 2 chặng |
| **`FR-07`** | Functional | GAP 4 | `UC-03` | Phase 2, 5, 7 | Automated test xác nhận 7 trường public đủ & 0 trường nhạy cảm lọt ra ngoài |
| **`FR-08`** | Functional | GAP 3, GAP 4 | `UC-03` | Phase 5, 7 | Mock FastAPI (3 đích) trả mã UID GS1 Digital Link đúng định dạng |
| **`FR-09`** | Functional | GAP 4, GAP 5 | `UC-03` | Phase 5, 7 | Gửi lặp trả `HTTP 409`, bảng đích không sinh bản ghi trùng |
| **`FR-10`** | Functional | GAP 4, GAP 5 | `UC-03` | Phase 5, 7 | Giả lập `HTTP 503` đẩy vào `retry_queue` và phục hồi 100% sau khi bật lại API |
| **`FR-11`** | Functional | GAP 5 | `UC-04` | Phase 5, 7 | `POST /recall-alert` bật cờ thu hồi trên Nhãn điện tử + Biên bản Mock Recall |
| **`FR-12`** | Functional | GAP 5 | `UC-01`, `UC-02`, `UC-04` | Phase 6 | Power BI `.pbix` 4 trang lọc slicer lô lỗi khoanh vùng đúng 100% |
| **`NFR-01`** | Non-Func | GAP 4, GAP 5 | `UC-03` | Phase 5, 7 | Pytest Idempotency suite đạt 100% Pass |
| **`NFR-02`** | Non-Func | GAP 4 | `UC-03` | Phase 5, 7 | Pytest Failover & Retry Queue suite đạt 100% Pass |
| **`NFR-03`** | Non-Func | GAP 5 | `UC-03`, `UC-04` | Phase 2, 4, 5 | Kiểm tra trường `retention_until_date >= expiry_date + 12 months` trên Canonical & Audit Log |
| **`NFR-04`** | Non-Func | GAP 4 | `UC-03` | Phase 5, 7, 8 | Kiểm tra schema Pydantic public payload + `.gitignore` chặn `.env` |
| **`NFR-05`** | Non-Func | GAP 5 | `UC-01`, `UC-04` | Phase 3, 4, 7 | Pytest assertion `abs(variance) == 0.0` cho mọi lô dữ liệu sạch |
| **`NFR-06`** | Non-Func | Toàn hệ thống | Toàn bộ | Phase 3, 8 | Clone mới → `docker compose up -d` → seed → `pytest` chạy xong `< 10 phút` |
