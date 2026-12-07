# ĐẶC TẢ BỘ DỮ LIỆU SẠCH GIẢ LẬP (`data/raw_clean/`)

**Mã tài liệu:** `DOC-P3-01`  
**Phiên bản:** 1.0 (Khớp 100% DDL PostgreSQL 16 Ngày 7 & Master Data Baseline Ngày 4)  
**Giai đoạn:** Phase 3 — Synthetic ERP Dataset & Database Setup  
**Thư mục dữ liệu:** [`data/raw_clean/`](../../data/raw_clean/) *(12 file CSV chuẩn UTF-8, tương ứng 1:1 với 12 bảng `staging.stg_*`)*

---

## 1. Tổng quan kiến trúc kịch bản giả lập (Tổ hợp Chế biến Thanh long Thuận Mỹ)

Bộ dữ liệu sạch `data/raw_clean/` mô phỏng trọn vẹn 1 chu kỳ sản xuất – chế biến – xuất phân phối khép kín của **Tổ hợp Chế biến Thanh long Long Châu** (xã Thuận Mỹ, tỉnh Tây Ninh (Long An cũ)) vận hành trên **SAP S/4HANA**:

- **Cấu trúc tổ chức & Đối tác (10 mã `GLN-13` Mod-10 hợp lệ):**
  - **1 Plant:** `VN01` (`8936012349009`).
  - **2 Storage Locations:** `SL01` — Cụm Tiếp nhận, Sơ chế & Kho mát (`8936012349016`) và `SL02` — Khu Chế biến sâu & Kho thành phẩm HACCP (`8936012349023`).
  - **3 Nhà cung cấp (`LFA1`):** `SUP-LA-001` (HTX Thuận Mỹ — `GlobalGAP`, `VN-LAOT-0045`), `SUP-LA-002` (Nông trại An Lục Long *(Dương Xuân Hội cũ)* — `VietGAP`, `VN-LAOT-0112`), `SUP-LA-003` (THT Tầm Vu — `GlobalGAP`, `VN-LAOT-0208`).
  - **4 Khách hàng (`KNA1`):** `CUS-VN-001` (Siêu thị Xanh Miền Nam), `CUS-VN-002` (Bách Hóa Việt), `CUS-VN-003` (Phân phối Nông sản Hà Nội), `CUS-VN-004` (XNK Nông sản Mekong).
- **Danh mục Vật tư & Đóng gói:**
  - **2 Nguyên liệu tươi (`ROH`):** `RM-DF-RED-FRESH` (Ruột đỏ) và `RM-DF-WHT-FRESH` (Ruột trắng) — `MEINS = KG`, miễn bắt buộc GTIN.
  - **4 SKU Thành phẩm (`FERT`):** `FG-DF-RED-250G`, `FG-DF-RED-500G`, `FG-DF-WHT-250G`, `FG-DF-MIX-500G` — mỗi SKU có 2 cấp thương mại (`PAC` → `GTIN-13`, `CS` thùng 20 gói → `GTIN-14`, tổng **8 mã GTIN Mod-10 hợp lệ**).
  - **4 Pa-lét Handling Unit (`VEKP-EXIDV`):** `089360123400000013`, `089360123400000020`, `089360123400000037`, `089360123400000044` (**SSCC-18 Mod-10 hợp lệ**), tách biệt hoàn toàn khỏi `MARA`/`MEAN`.
- **Bao phủ 4 kịch bản nghiệp vụ cốt lõi:** (1) **Tách lô `1→N`**, (2) **Gộp lô `N→1`** (phối trộn Đỏ & Trắng), (3) **Hao hụt kép** (Phế phẩm vỏ/quả dập `Mvt 551` + Bay hơi ẩm *Process Loss*), và (4) **Đóng gói Pa-lét `SSCC-18` & Giao hàng `Mvt 601`**.

---

## 2. Bảng kê 5 Lô nguyên liệu đầu vào, Xuất xứ vùng trồng & Kết quả QA

> **Tổng nguyên liệu nhập kho `SL01` (`Mvt 101`) & chuyển kho `SL01 → SL02` (`Mvt 311`):** **`4,200.000 KG`**  
> **Tiêu hao sản xuất (`Mvt 261`):** **`3,600.000 KG`** | **Tồn kho nguyên liệu tươi còn lại tại `SL02`:** **`600.000 KG`** *(300.000 KG Lô 4 + 300.000 KG Lô 5)*.

| STT | Mã Lô NL (`CHARG`) | Vật tư (`MATNR`) | Số PO (`EBELN`) | Nhà cung cấp (`LIFNR`) | Mã vùng trồng (`Z_PUC_CODE`) | Chứng nhận (`Z_CERT_STD`) | Khối lượng nhập (`KG`) | Ngày PO | Ngày GR `101` (`SL01`) | Ngày QA (`SL01`) & Brix | Ngày chuyển `311` (`SL01→SL02`) |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | ---: | :---: | :---: | :---: | :---: |
| **1** | `RM20261101R01` | `RM-DF-RED-FRESH` | `4500001001` | `SUP-LA-001` | `VN-LAOT-0045` | `GlobalGAP` | `1,000.000` | `2026-10-31` | `2026-11-01` | `2026-11-01` (`PASSED`, `13.50°`) | `2026-11-02` |
| **2** | `RM20261102R02` | `RM-DF-RED-FRESH` | `4500001002` | `SUP-LA-002` | `VN-LAOT-0112` | `VietGAP` | `800.000` | `2026-11-01` | `2026-11-02` | `2026-11-02` (`PASSED`, `14.00°`) | `2026-11-03` |
| **3** | `RM20261102W01` | `RM-DF-WHT-FRESH` | `4500001003` | `SUP-LA-003` | `VN-LAOT-0208` | `GlobalGAP` | `1,200.000` | `2026-11-01` | `2026-11-02` | `2026-11-02` (`PASSED`, `12.80°`) | `2026-11-03` |
| **4** | `RM20261103R03` | `RM-DF-RED-FRESH` | `4500001004` | `SUP-LA-001` | `VN-LAOT-0045` | `GlobalGAP` | `600.000` | `2026-11-02` | `2026-11-03` | `2026-11-03` (`PASSED`, `13.80°`) | `2026-11-04` |
| **5** | `RM20261103W02` | `RM-DF-WHT-FRESH` | `4500001005` | `SUP-LA-002` | `VN-LAOT-0112` | `VietGAP` | `600.000` | `2026-11-02` | `2026-11-03` | `2026-11-03` (`PASSED`, `12.50°`) | `2026-11-04` |
| | **Tổng cộng** | **2 loại NL `ROH`** | **5 POs** | **3 NCC** | **3 Mã vùng** | — | **`4,200.000`** | — | — | **100% `PASSED`** | **`4,200.000 KG`** |

---

## 3. Phân tích 4 Lệnh sản xuất, Phả hệ lô N–N & Kiểm toán Mass Balance Chặng 1

Mỗi Lệnh sản xuất (`AUFNR` dạng số chuẩn SAP) bao trọn **Routing 11 công đoạn chế biến thanh long sấy lạnh** tại `SL02` (Rửa → Phân loại → Bóc vỏ → Cắt lát 5–7 mm → Chần → Ngâm $K_2S_2O_5$ 3g/l + Vitamin C 0.15% → Để ráo → Sấy lạnh Heat Pump 50–70°C, 10–15h, ẩm `< 15%` → Túi nhôm hút chân không → Dán nhãn QR Camera AI).

### 3.1. Bảng kiểm toán Mass Balance Chặng 1 (Sản xuất tại `SL02`)
> **Công thức kiểm toán:** $\text{Input (261)} = \text{Output TP (101)} + \text{Phế phẩm vật lý (551)} + \text{Bay hơi ẩm (Process Loss)}$

| Lệnh SX (`AUFNR`) | Kịch bản phả hệ | Lô NL Đầu vào (`Mvt 261`) | Tổng Input (`KG`) | Lô TP Đầu ra (`Mvt 101`) | Tổng Output (`KG`) | Phế phẩm `551` (`KG`) | Bay hơi ẩm (`KG`) | Sai lệch (`KG` / `%`) |
| :---: | :--- | :--- | ---: | :--- | ---: | ---: | ---: | :---: |
| **`10000451`** | **Tách lô `1 → N`** *(1 lô đỏ → 2 quy cách)* | `RM20261101R01` (`1,000.000 KG`) | `1,000.000` | • `FG20261103R01` (`FG-DF-RED-250G`: 240 PAC = `60.000 KG`, ẩm `12.40%`)<br>• `FG20261103R02` (`FG-DF-RED-500G`: 120 PAC = `60.000 KG`, ẩm `12.60%`) | `120.000` | `80.000` | `800.000` | **`0.000` (`0.00%`)** |
| **`10000452`** | **Gộp lô `N → 1`** *(Phối trộn Đỏ + Trắng)* | • `RM20261103R03` (`300.000 KG`)<br>• `RM20261103W02` (`300.000 KG`) | `600.000` | • `FG20261104M01` (`FG-DF-MIX-500G`: 140 PAC = `70.000 KG`, ẩm `13.10%`) | `70.000` | `45.000` *(22.5 + 22.5)* | `485.000` | **`0.000` (`0.00%`)** |
| **`10000453`** | **Đơn lô `1 → 1`** *(Ruột đỏ 500g)* | `RM20261102R02` (`800.000 KG`) | `800.000` | • `FG20261104R03` (`FG-DF-RED-500G`: 190 PAC = `95.000 KG`, ẩm `12.80%`) | `95.000` | `60.000` | `645.000` | **`0.000` (`0.00%`)** |
| **`10000454`** | **Tách lô `1 → N`** *(Ruột trắng theo ca sấy)* | `RM20261102W01` (`1,200.000 KG`) | `1,200.000` | • `FG20261105W01` (`FG-DF-WHT-250G`: 340 PAC = `85.000 KG`, ẩm `13.20%`)<br>• `FG20261105W02` (`FG-DF-WHT-250G`: 240 PAC = `60.000 KG`, ẩm `12.90%`) | `145.000` | `90.000` | `965.000` | **`0.000` (`0.00%`)** |
| **TỔNG** | **4 Lệnh (`TECO`)** | **5 Raw Batches** | **`3,600.000`** | **6 Finished Batches** | **`430.000`** | **`275.000`** | **`2,895.000`** | **`0.000` (`0.00%`)** |

### 3.2. Bảng tính toán Phả hệ lô N–N dự kiến (`can_batch_genealogy` — Anti-Double-Counting)

> Để chuẩn bị cho Phase 4 (`event_mapper.py`), bảng dưới đây chốt trước **7 cạnh có hướng** (`parent_batch_uid → child_batch_uid`) kèm `allocation_ratio` (tổng tỷ trọng trên mỗi lệnh = `1.000000`, tuyệt đối không cộng dồn trùng):

| Cạnh | `aufnr` | `parent_batch_uid` (Raw) | `child_batch_uid` (Finished) | `allocation_ratio` | `allocated_input_kg` | `allocated_output_kg` | `allocated_scrap_kg` | `allocated_process_loss_kg` |
| :-: | :---: | :--- | :--- | :---: | ---: | ---: | ---: | ---: |
| 1 | `10000451` | `RM-DF-RED-FRESH#RM20261101R01` | `FG-DF-RED-250G#FG20261103R01` | `0.500000` | `500.000` | `60.000` | `40.000` | `400.000` |
| 2 | `10000451` | `RM-DF-RED-FRESH#RM20261101R01` | `FG-DF-RED-500G#FG20261103R02` | `0.500000` | `500.000` | `60.000` | `40.000` | `400.000` |
| 3 | `10000452` | `RM-DF-RED-FRESH#RM20261103R03` | `FG-DF-MIX-500G#FG20261104M01` | `0.500000` | `300.000` | `35.000` | `22.500` | `242.500` |
| 4 | `10000452` | `RM-DF-WHT-FRESH#RM20261103W02` | `FG-DF-MIX-500G#FG20261104M01` | `0.500000` | `300.000` | `35.000` | `22.500` | `242.500` |
| 5 | `10000453` | `RM-DF-RED-FRESH#RM20261102R02` | `FG-DF-RED-500G#FG20261104R03` | `1.000000` | `800.000` | `95.000` | `60.000` | `645.000` |
| 6 | `10000454` | `RM-DF-WHT-FRESH#RM20261102W01` | `FG-DF-WHT-250G#FG20261105W01` | `0.586207` | `703.448` | `85.000` | `52.759` | `565.690` |
| 7 | `10000454` | `RM-DF-WHT-FRESH#RM20261102W01` | `FG-DF-WHT-250G#FG20261105W02` | `0.413793` | `496.552` | `60.000` | `37.241` | `399.310` |
| | **Tổng 7 cạnh** | **5 Raw Batches** | **6 Finished Batches** | — | **`3,600.000`** | **`430.000`** | **`275.000`** | **`2,895.000`** |

---

## 4. Phân phối Thành phẩm, Pa-lét `SSCC-18` & Kiểm toán Mass Balance Chặng 2

### 4.1. Chi tiết 4 Chuyến giao hàng & Handling Unit Pa-lét (`LIKP` + `Mvt 601` + `VEKP`)

| Chuyến | Delivery (`VBELN`) | Khách hàng (`KUNNR`) | Pa-lét `SSCC-18` (`VEKP-EXIDV`) | SKU (`MATNR`) | Lô TP (`CHARG`) | Số thùng (`CS`) | Quy đổi (`PAC` / `KG`) | Thời điểm đóng Pa-lét | Ngày xuất `601` |
| :-: | :---: | :---: | :---: | :--- | :---: | ---: | :---: | :---: | :---: |
| **1** | `80000501` | `CUS-VN-001` | `089360123400000013` | `FG-DF-RED-250G` | `FG20261103R01` | `10.000` | `200 PAC` / `50.000 KG` | `2026-11-05T14:00:00+07:00` | `2026-11-06` |
| **2** | `80000502` | `CUS-VN-002` | `089360123400000020` | `FG-DF-RED-500G` | `FG20261104R03` | `8.000` | `160 PAC` / `80.000 KG` | `2026-11-05T16:00:00+07:00` | `2026-11-06` |
| **3** | `80000503` | `CUS-VN-003` | `089360123400000037` | `FG-DF-WHT-250G` | `FG20261105W02` | `12.000` | `240 PAC` / `60.000 KG` | `2026-11-06T14:00:00+07:00` | `2026-11-07` |
| **4** | `80000504` | `CUS-VN-004` | `089360123400000044` | `FG-DF-MIX-500G` | `FG20261104M01` | `6.000` | `120 PAC` / `60.000 KG` | `2026-11-06T16:30:00+07:00` | `2026-11-07` |
| | **Tổng** | **4 Khách hàng** | **4 Pa-lét Mod-10** | **4 SKUs** | **4 Lô xuất** | **`36.000`** | **`250.000 KG`** | — | — |

### 4.2. Bảng đối soát Mass Balance Chặng 2 (Toàn bộ 6 Lô Thành phẩm tại `SL02`)
> **Công thức kiểm toán:** $\text{Sản lượng TP (101)} = \text{Tồn kho SL02} + \text{Đã xuất giao (601)} + \text{Hủy/Hao hụt TP (551)}$

| Lô TP (`CHARG`) | SKU (`MATNR`) | Sản lượng `101` (`KG` / `PAC`) | Đã giao `601` (`KG` / `CS`) | Tồn kho `SL02` (`KG` / `PAC`) | Hủy TP (`KG`) | Sai lệch (`KG` / `%`) |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| `FG20261103R01` | `FG-DF-RED-250G` | `60.000` *(240 PAC)* | `50.000` *(10 CS)* | `10.000` *(40 PAC = 2 CS)* | `0.000` | **`0.000` (`0.00%`)** |
| `FG20261103R02` | `FG-DF-RED-500G` | `60.000` *(120 PAC)* | `0.000` *(0 CS)* | `60.000` *(120 PAC = 6 CS)* | `0.000` | **`0.000` (`0.00%`)** |
| `FG20261104M01` | `FG-DF-MIX-500G` | `70.000` *(140 PAC)* | `60.000` *(6 CS)* | `10.000` *(20 PAC = 1 CS)* | `0.000` | **`0.000` (`0.00%`)** |
| `FG20261104R03` | `FG-DF-RED-500G` | `95.000` *(190 PAC)* | `80.000` *(8 CS)* | `15.000` *(30 PAC)* | `0.000` | **`0.000` (`0.00%`)** |
| `FG20261105W01` | `FG-DF-WHT-250G` | `85.000` *(340 PAC)* | `0.000` *(0 CS)* | `85.000` *(340 PAC = 17 CS)* | `0.000` | **`0.000` (`0.00%`)** |
| `FG20261105W02` | `FG-DF-WHT-250G` | `60.000` *(240 PAC)* | `60.000` *(12 CS)* | `0.000` *(0 PAC)* | `0.000` | **`0.000` (`0.00%`)** |
| **TỔNG CHẶNG 2** | **6 Lô TP** | **`430.000 KG`** | **`250.000 KG`** | **`180.000 KG`** | **`0.000 KG`** | **`0.000` (`0.00%`)** |

---

## 5. Ma trận Dòng thời gian Chứng từ (Document Flow Timeline Matrix)

Kiểm chứng 100% tính đơn điệu thời gian trên toàn chuỗi (`PO ≤ GR 101 ≤ QA NL ≤ Chuyển kho 311 ≤ Order Date ≤ GI 261 ≤ GR 101 TP ≤ QA TP ≤ Đóng gói SSCC ≤ Giao hàng 601`):

| Luồng / Lệnh SX | Lô NL (`CHARG`) | PO Date | GR `101` (`SL01`) | QA NL (`SL01`) | Transfer `311` (`SL01→SL02`) | Order Date | GI `261` | GR `101` TP | QA TP (`SL02`) | Đóng gói `SSCC` | Giao `601` | Kiểm chứng |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Lệnh `10000451`** → `FG20261103R01` | `RM20261101R01` | `10-31` | `11-01` | `11-01` | `11-02` | `11-02` | `11-02` | `11-03` | `11-03` | `11-05` | `11-06` | ✅ PASS |
| **Lệnh `10000451`** → `FG20261103R02` | `RM20261101R01` | `10-31` | `11-01` | `11-01` | `11-02` | `11-02` | `11-02` | `11-03` | `11-03` | *(Tồn SL02)* | *(Tồn SL02)* | ✅ PASS |
| **Lệnh `10000452`** → `FG20261104M01` | `RM20261103R03` + `RM20261103W02` | `11-02` | `11-03` | `11-03` | `11-04` | `11-04` | `11-04` | `11-04` | `11-05` | `11-06` | `11-07` | ✅ PASS |
| **Lệnh `10000453`** → `FG20261104R03` | `RM20261102R02` | `11-01` | `11-02` | `11-02` | `11-03` | `11-03` | `11-03` | `11-04` | `11-04` | `11-05` | `11-06` | ✅ PASS |
| **Lệnh `10000454`** → `FG20261105W01` | `RM20261102W01` | `11-01` | `11-02` | `11-02` | `11-03` | `11-04` | `11-04` | `11-05` | `11-05` | *(Tồn SL02)* | *(Tồn SL02)* | ✅ PASS |
| **Lệnh `10000454`** → `FG20261105W02` | `RM20261102W01` | `11-01` | `11-02` | `11-02` | `11-03` | `11-04` | `11-04` | `11-05` | `11-05` | `11-06` | `11-07` | ✅ PASS |
