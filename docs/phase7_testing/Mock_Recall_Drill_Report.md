# BIÊN BẢN DIỄN TẬP THU HỒI SẢN PHẨM GIẢ ĐỊNH (MOCK RECALL DRILL REPORT)

**Mã hồ sơ diễn tập:** `MRD-2026-001`  
**Tác giả / Điều phối dự án:** Lý Lê Minh (Minh Lê)  
**Tiêu chuẩn đánh giá sự phù hợp:** **TCVN 12850:2019** (Yêu cầu chung đối với hệ thống truy xuất nguồn gốc) • **Luật số 78/2025/QH15** • **Nghị định 37/2026/NĐ-CP** (Điều 23, Điều 52 Khoản 6–7, Điều 53 Khoản 3) • **Nghị định 372/2026/NĐ-CP**  
**Đơn vị thực hiện:** Tổ hợp Chế biến Thanh long Long Châu — Plant `VN01` (`SL01` & `SL02`), Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)`  
**Hệ thống sử dụng:** SAP-to-Vietnam Traceability Bridge (PostgreSQL `WITH RECURSIVE` Views + Integration Adapter + Mock National Platform + Power BI Trang 3)

---

## 1. Thông tin Cuộc Diễn tập & Hội đồng Tham gia (Theo Ma trận RACI)

| Hạng mục | Thông tin ghi nhận thực tế |
| :--- | :--- |
| **Mã hồ sơ / Ngày diễn tập** | `MRD-2026-001` — Ngày `11/12/2026` |
| **Phạm vi kiểm chứng** | Toàn trình 2 chiều (**Backward Tracing** → **Forward Tracking** → **Mass Balance Reconciliation** → **Kích hoạt Cảnh báo Nhãn điện tử NĐ 372**) |
| **Chế độ thực thi** | Kiểm chứng tự động End-to-End (`tests/test_pipeline.py::TestGroup4MockRecallDrill::test_tc_rec_01_full_mock_recall_drill_split_batch` & `test_tc_rec_02`) kết hợp đối chiếu Power BI Trang 3 (*Interactive Batch Recall Simulator*) |
| **SLA Thời gian mục tiêu** | **< 5 phút (`300 giây`)** theo Quy chế quản trị thu hồi (`DOC-P2-04`) |
| **Thời gian thực thi thực tế** | **`0.90 giây`** cho toàn bộ chu trình tự động `TC_REC_01` (gồm truy ngược SQL, truy xuôi SQL, đối soát Mass Balance & kích hoạt đồng thời 2 API `POST /api/v1/e-label/recall-alert`) — nhanh gấp **> 330 lần** SLA mục tiêu |
| **Đánh giá tuân thủ SLA** | **ĐẠT XUẤT SẮC (PASS)** |

### Thành phần Hội đồng Diễn tập (Khớp 100% Ma trận RACI `DOC-P2-04` — Hoạt động #9 & #10)

| Chức danh / Vai trò | Phân quyền RACI | Trách nhiệm trong cuộc diễn tập `MRD-2026-001` |
| :--- | :---: | :--- |
| **Plant Director / Compliance** | **A** *(Accountable)* | Phê duyệt chính thức lệnh thu hồi, chịu trách nhiệm giải trình tuân thủ TCVN 12850 & làm việc với cơ quan quản lý |
| **QA Manager** | **R** *(Responsible)* | Khởi phát kịch bản nghi nhiễm, chủ trì truy ngược/truy xuôi phả hệ, xác nhận đối soát Mass Balance `100.00%` và lập biên bản diễn tập |
| **IT Integration Lead** | **R** *(Responsible)* | Vận hành Integration Adapter (`trigger_recall_alert`), giám sát đồng bộ `POST /api/v1/e-label/recall-alert` và xác nhận lưu vết `int_audit_log` ≥ 12 tháng sau HSD |
| **SAP MM/PP Key User** | **C** *(Consulted)* | Xác minh chứng từ SAP gốc (`PO 4500001001`, `AUFNR 10000451`, `Delivery 80000501`), phối hợp phong tỏa tồn kho `SL02` (`Blocked Stock`) |
| **MDG Data Steward** | **I** *(Informed)* | Nhận thông báo trạng thái khóa lô và đối chiếu mã định danh `GTIN-14`, `GLN-13`, `SSCC-18` |

---

## 2. Kịch bản Giả định Kích hoạt Sự cố

- **Tình huống giả định:** Trong đợt kiểm tra lưu mẫu hậu kiểm tại kho thành phẩm `SL02` và phản hồi thử nghiệm ngoại kiểm, bộ phận QA phát hiện **nghi vấn sai lệch chỉ tiêu độ ẩm / vi sinh** trên lô thành phẩm:
  - **Mã định danh lô (`batch_uid`):** `FG-DF-RED-250G#FG20261103R01`
  - **Sản phẩm:** Thanh long sấy lạnh ruột đỏ gói 250g (`GTIN-14: 08936012340013`, `AI (10): FG20261103R01`)
  - **Ngày sản xuất (`HSDAT`) / Hạn sử dụng (`VFDAT`):** `2026-11-03` / `2027-11-03`
- **Yêu cầu nghiệp vụ đặt ra cho hệ thống:**
  1. Truy ngược tức thì về Lệnh sản xuất, lô nguyên liệu tươi đầu vào, Nhà cung cấp (`GLN-13`), Mã số vùng trồng (`Z_PUC_CODE`) và chứng từ PO gốc.
  2. Truy xuôi từ lô nguyên liệu gốc để phát hiện **toàn bộ các lô thành phẩm anh em** sinh ra từ cùng lô nguyên liệu (kịch bản **Tách lô `1 → N`**), bao gồm cả các lô còn nằm nguyên trong kho `SL02` chưa xuất bán.
  3. Chứng minh **Cân đối khối lượng (Mass Balance) = `100.00%`** (sai lệch `0.000 KG`).
  4. Kích hoạt cảnh báo thu hồi công khai (`RECALLED`) trên **Nhãn điện tử NĐ 372** cho toàn bộ các lô bị ảnh hưởng mà không làm rò rỉ dữ liệu thương mại/B2B.

---

## 3. Kết quả Truy ngược Nguồn gốc (Backward Tracing — `canonical.v_backward_trace`)

Truy vấn 1 lệnh SQL `WITH RECURSIVE` trên `canonical.v_backward_trace` cho `fg_batch_uid = 'FG-DF-RED-250G#FG20261103R01'` trả về đầy đủ chuỗi phả hệ ngược:

| Thuộc tính Truy ngược | Giá trị Truy xuất Thực tế từ PostgreSQL |
| :--- | :--- |
| **Lô Thành phẩm nghi nhiễm** | `FG-DF-RED-250G#FG20261103R01` (`GTIN-14: 08936012340013`, Độ ẩm QA: `12.40%`) |
| **Lệnh Sản xuất (`AUFNR`)** | **`10000451`** (Ngày sấy lạnh: `2026-11-03`, tại Xưởng `SL02` — `GLN: 8936012349023`) |
| **Đường dẫn phả hệ (`path_display`)** | `RM-DF-RED-FRESH#RM20261101R01 -> FG-DF-RED-250G#FG20261103R01` (`hop_depth = 1`) |
| **Tỷ trọng & Khối lượng phân bổ** | `allocation_ratio = 0.500000` (`500.000 KG` NL tươi → `60.000 KG` TP gói 250g) |
| **Lô Nguyên liệu tươi gốc (`ROH`)** | **`RM-DF-RED-FRESH#RM20261101R01`** (Thanh long tươi ruột đỏ) |
| **Chứng từ Mua hàng (`PO`) & Nhập kho** | **`PO 4500001001`** — Nhập kho `SL01` (`GLN: 8936012349016`) lúc `2026-11-01 08:00+07:00` |
| **Nhà cung cấp (`SUPPLIER`)** | **`SUP-LA-001`** — HTX Thanh long Thuận Mỹ (`GLN: 8936021010013`, Vùng: Tây Ninh *(Long An cũ)*) |
| **Mã số vùng trồng & Chứng nhận** | **`Z_PUC_CODE: VN-LAOT-0045`** • Chứng nhận: **`GlobalGAP`** |
| **Kết quả Kiểm định QA đầu vào** | `QA Date: 2026-11-01` • Trạng thái: **`PASSED`** • Độ Brix: **`13.50`** • Độ ẩm tươi: **`84.50%`** |

---

## 4. Kết quả Truy xuôi & Khoanh vùng Phạm vi Thu hồi (Forward Tracking — `canonical.v_forward_trace_recall`)

Từ lô nguyên liệu gốc **`RM-DF-RED-FRESH#RM20261101R01`**, hệ thống thực thi truy vấn `canonical.v_forward_trace_recall` (kết hợp `LEFT JOIN canonical.can_handling_units` để bảo toàn tuyệt đối các lô chưa xuất bán) và phát hiện **2 lô thành phẩm bị ảnh hưởng** thuộc kịch bản **Tách lô `1 → N`**:

| Lô Thành phẩm (`batch_ai10`) | Sản phẩm & `GTIN-14` | Trạng thái Xuất (`dispatch_status`) | Sản lượng `101` (KG) | Tồn kho `SL02` cần phong tỏa (KG) | Đã xuất thị trường `601` (KG) | Khách hàng & `GLN-13` | Chứng từ Giao (`VBELN`) & Pa-lét `SSCC-18` |
| :--- | :--- | :---: | ---: | ---: | ---: | :--- | :--- |
| **`FG20261103R01`** *(Lô khởi phát)* | Thanh long sấy lạnh ruột đỏ gói 250g (`08936012340013`) | `PARTIALLY_SHIPPED` | `60.000` | **`10.000`** | **`50.000`** | **`CUS-VN-001`** — Hệ thống Siêu thị Xanh Miền Nam (`8936032010019`, TP. HCM) | `VBELN 80000501` • `10` thùng (`18936012340010`) • **`SSCC 089360123400000013`** |
| **`FG20261103R02`** *(Lô anh em phát hiện mới)* | Thanh long sấy lạnh ruột đỏ gói 500g (`08936012340020`) | `IN_STOCK_SL02` | `60.000` | **`60.000`** | `0.000` | *(Chưa xuất bán — 0 khách hàng)* | *(Chưa đóng Pa-lét xuất — Phong tỏa 100% tại `SL02`)* |
| **TỔNG CỘNG PHẠM VI THU HỒI** | **2 Lô Thành phẩm (`FERT`)** | **1 Đã xuất / 1 Tồn kho** | **`120.000`** | **`70.000`** | **`50.000`** | **1 Khách hàng B2B** | **1 Delivery / 1 Pa-lét SSCC-18** |

> **Giá trị kiểm soát rủi ro thực tiễn:** Nhờ truy xuôi từ lô nguyên liệu gốc `RM20261101R01` với cơ chế `LEFT JOIN`, hệ thống phát hiện kịp thời **lô anh em `FG20261103R02` (`60.000 KG`)** đang còn nguyên trong kho `SL02` (chưa xuất hàng), giúp doanh nghiệp phong tỏa ngay **`70.000 KG` (`58.33%` tổng sản lượng bị ảnh hưởng)** ngay tại nhà máy mà không phải tốn chi phí thu hồi ngoài thị trường.

---

## 5. Bảng Kiểm toán Cân đối Khối lượng (Mass Balance Reconciliation — `100.00%`)

### 5.1. Chặng 1 — Cân đối Sản xuất (Lệnh SX `10000451` — `canonical.v_mass_balance_production`)

| Thành phần Khối lượng (SSOT `can_cte_event_items`) | Movement / Role | Khối lượng (KG) | Tỷ trọng trên Đầu vào (%) |
| :--- | :---: | ---: | ---: |
| **Tổng Nguyên liệu tươi xuất sản xuất (`Input 261`)** | `Mvt 261` / `INPUT` | **`1,000.000`** | **`100.00%`** |
| ↳ Thành phẩm sấy lạnh nhập kho (`Output 101`: `R01 60 KG + R02 60 KG`) | `Mvt 101` / `OUTPUT` | `120.000` | `12.00%` |
| ↳ Phế phẩm vật lý loại bỏ (`Scrap 551`: vỏ, cuống, quả dập) | `Mvt 551` / `SCRAP` | `80.000` | `8.00%` |
| ↳ Hao hụt bay hơi ẩm công đoạn sấy lạnh (`Process Loss`) | `PROCESS_LOSS` | `800.000` | `80.00%` |
| **Tổng Đầu ra đã giải trình (`Output + Scrap + Process Loss`)** | — | **`1,000.000`** | **`100.00%`** |
| **Sai lệch Chặng 1 (`Variance = Input - Accounted Output`)** | — | **`0.000`** | **`0.0000%` (`is_balanced = TRUE`)** |

### 5.2. Chặng 2 — Cân đối Phạm vi Thu hồi Thành phẩm (`FG20261103R01` + `FG20261103R02`)

| Thành phần Khối lượng Thành phẩm | Khối lượng (KG) | Tỷ lệ trên Tổng sản lượng (%) | Trạng thái Kiểm soát |
| :--- | ---: | ---: | :--- |
| **Tổng Thành phẩm cần thu hồi (`Produced 101`)** | **`120.000`** | **`100.00%`** | Xác định đủ 2/2 lô (`R01`, `R02`) |
| ↳ Phong tỏa nội bộ tại Kho `SL02` (`10.000 KG R01 + 60.000 KG R02`) | `70.000` | `58.33%` | Chuyển `Blocked Stock` tại `SL02` |
| ↳ Thu hồi ngoài thị trường (`CUS-VN-001`, `Delivery 80000501`, `SSCC ...0013`) | `50.000` | `41.67%` | Gửi thông báo thu hồi trực tiếp theo `GLN` & `SSCC` |
| ↳ Hao hụt / Hủy thành phẩm (`FG Scrap 551`) | `0.000` | `0.00%` | Không phát sinh |
| **Tổng đã khoanh vùng & kiểm soát (`SL02 + Market + Scrap`)** | **`120.000`** | **`100.00%`** | **ĐẠT CHUẨN TCVN 12850 (0.000 KG thất lạc)** |

> **Kiểm chứng bổ sung kịch bản Gộp lô `N → 1` (`TC_REC_02` — `FG20261104M01`):** Đối soát đồng thời cho lô gộp từ 2 lô nguyên liệu (`RM20261103R03` + `RM20261103W02` trên Lệnh `10000452`) xác nhận cơ chế khử trùng lặp trả đúng **`1` lô TP = `70.000 KG`** (`10.000 KG` tồn `SL02` + `60.000 KG` giao `CUS-VN-004` qua `SSCC 089360123400000044`), tỷ lệ kiểm soát đạt **`100.00%`** và **không xảy ra lỗi cộng đúp thành `140.000 KG`**.

---

## 6. Bằng chứng Kích hoạt Cảnh báo Nhãn điện tử (NĐ 37/2026 Đ.52–53 & NĐ 372/2026)

Ngay sau khi xác định đủ 2 lô bị ảnh hưởng, hàm `trigger_recall_alert` đã thực thi đồng bộ trạng thái thu hồi trên cả PostgreSQL nội bộ lẫn Nền tảng Nhãn điện tử công khai:

| Hạng mục Kiểm chứng | Lô `FG20261103R01` | Lô `FG20261103R02` |
| :--- | :--- | :--- |
| **Cập nhật DB `canonical.can_batches`** | `recall_status = 'RECALLED'` | `recall_status = 'RECALLED'` |
| **API Ghi (`POST /api/v1/e-label/recall-alert`)** | `HTTP 200 OK` • `sync_outcome = 'SUCCESS'` | `HTTP 200 OK` • `sync_outcome = 'SUCCESS'` |
| **Target-Scoped `X-Idempotency-Key`** | `RECALL-ALERT-08936012340013-FG20261103R01::E_LABEL` | `RECALL-ALERT-08936012340020-FG20261103R02::E_LABEL` |
| **URL Công khai (Không cần đăng nhập — K6 Đ.52)** | `GET /api/v1/e-label/08936012340013/FG20261103R01` → `200 OK` | `GET /api/v1/e-label/08936012340020/FG20261103R02` → `200 OK` |
| **Trạng thái hiển thị cho Người tiêu dùng (K7 Đ.52)** | `recall_status: "RECALLED"`, kèm lý do `MRD-2026-001`, hotline `1800-893-2026` & hướng dẫn thu hồi | `recall_status: "RECALLED"`, kèm lý do `MRD-2026-001`, hotline `1800-893-2026` & hướng dẫn thu hồi |
| **Kiểm toán Bảo mật (Privacy Hygiene)** | **0** trường `PUBLIC_FORBIDDEN_FIELDS` / thương mại | **0** trường `PUBLIC_FORBIDDEN_FIELDS` / thương mại |
| **Lưu vết `integration.int_audit_log`** | Append-only (`event_id IS NULL`, `sync_outcome = 'SUCCESS'`) | Append-only (`event_id IS NULL`, `sync_outcome = 'SUCCESS'`) |
| **Mốc Lưu trữ Pháp lý (K3 Đ.53 NĐ 37)** | **`retention_until_date = 2028-11-03`** (`HSD 2027-11-03 + 12 tháng`) | **`retention_until_date = 2028-11-03`** (`HSD 2027-11-03 + 12 tháng`) |

---

## 7. Kết luận Đánh giá Sự phù hợp TCVN 12850:2019 & Hành động Cải tiến (CAPA)

### 7.1. Kết luận Đánh giá Sự phù hợp
Cuộc diễn tập thu hồi giả định **`MRD-2026-001`** được đánh giá **ĐẠT YÊU CẦU HOÀN TOÀN (100% CONFORMANT)** theo **TCVN 12850:2019**, **Nghị định 37/2026/NĐ-CP** và **Nghị định 372/2026/NĐ-CP**:
1. **Tốc độ khoanh vùng:** Toàn trình tự động hoàn tất trong **`0.90 giây`** (đáp ứng vượt mức SLA `< 5 phút`).
2. **Độ phủ phả hệ 2 chiều:** Truy ngược chính xác 100% về mã vùng trồng `VN-LAOT-0045` & NCC `SUP-LA-001`; truy xuôi phát hiện đủ cả nhánh đã xuất giao lẫn lô anh em còn tồn kho `SL02`.
3. **Độ chính xác kế toán vật tư:** Cả Chặng 1 (`1,000.000 KG`) và Chặng 2 (`120.000 KG`) đạt **Mass Balance `100.00%` (sai lệch `0.000 KG`)**.
4. **Minh bạch & Bảo mật:** Cảnh báo `RECALLED` kích hoạt tức thời trên Nhãn điện tử công khai không cần đăng nhập với **0%** rò rỉ dữ liệu giá/hợp đồng/B2B và mốc lưu vết kéo dài tới **`2028-11-03`**.

### 7.2. Hành động Phòng ngừa & Cải tiến (CAPA) đề xuất cho giai đoạn Production (SAP S/4HANA)
- **CAPA-01 (Tích hợp khóa tồn kho tự động trên SAP S/4HANA):** Khi `trigger_recall_alert` kích hoạt ở môi trường thực tế, bổ sung bước gọi OData `API_MATERIAL_DOCUMENT_SRV` (`Movement Type 344` — chuyển `Unrestricted Stock` sang `Blocked Stock` tại `SL02`) nhằm chặn tuyệt đối việc xuất nhầm `70.000 KG` tồn kho đang phong tỏa.
- **CAPA-02 (Thông báo đa kênh tới Khách hàng B2B):** Mở rộng Adapter tự động xuất danh sách `customer_gln` & `sscc_18` bị ảnh hưởng sang kênh email/EDI cảnh báo trực tiếp cho bộ phận QA của nhà phân phối (`CUS-VN-001`) song song với việc bật cảnh báo trên Nhãn điện tử người tiêu dùng.
- **CAPA-03 (Lịch diễn tập định kỳ):** Duy trì tần suất diễn tập Mock Recall tối thiểu **2 lần/năm** (luân phiên giữa kịch bản Tách lô `1 → N` và Gộp lô `N → 1`) và lưu trữ biên bản tối thiểu **12 tháng sau HSD** theo Khoản 3 Điều 53 NĐ 37/2026/NĐ-CP.
