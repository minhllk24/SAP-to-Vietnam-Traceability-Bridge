# SCENARIO CATALOG & ONE-COMMAND DATABASE SEEDING GUIDE

**Mã tài liệu:** `DOC-P3-02`  
**Phiên bản:** 1.0 (Hoàn tất Phase 3 — Exit Gate Phase 3)  
**Giai đoạn:** Phase 3 — Synthetic ERP Dataset & Database Setup  
**Tài liệu liên quan:** [`01_Clean_Dataset_Specification.md`](01_Clean_Dataset_Specification.md) • [`03_DQ_Rules_Catalog.md`](../phase2_architecture/03_DQ_Rules_Catalog.md) • [`src/seed_data.py`](../../src/seed_data.py)

---

## 1. Chiến lược Thiết kế Tập lỗi (**Clean + Isolated Faults**) & Vai trò `gln_registry.csv`

### 1.1. Nguyên tắc Cô lập lỗi (`Clean + Isolated Faults`)
Thư mục [`data/raw_dirty/`](../../data/raw_dirty/) kế thừa **nguyên vẹn 103 dòng dữ liệu sạch** từ `data/raw_clean/`, sau đó **chèn bổ sung 36 dòng dữ liệu lỗi cô lập** (sử dụng mã SKU, số lô, số chứng từ và lệnh sản xuất riêng biệt mang hậu tố `ERR` / đầu số `4900009xxx`, `1000049x`, `80000599`).

**Lợi ích kiến trúc cho Phase 4, Phase 6 & Demo phỏng vấn:**
- Khi chạy `py src/seed_data.py --mode dirty` và kích hoạt `dq_validator.py` (Phase 4), **100% bản ghi lỗi (`ERR-01`..`ERR-10`) bị chặn và ghi log vào `governance.dq_exceptions`**, trong khi **103 bản ghi sạch vẫn vượt qua DQ Gate trơn tru** vào `canonical.*` để trình diễn đồng thời cả **Trang 1 Power BI (DQ Health)** lẫn **Trang 2–3 Power BI (Traceability & Recall Simulator)** trên cùng một database.

### 1.2. Vai trò của [`data/reference/gln_registry.csv`](../../data/reference/gln_registry.csv)
Do bảng SAP chuẩn `T001W`/`T001L` (`stg_locations`) và `LFA1`/`KNA1` (`stg_bp`) ở dạng cơ bản không chứa trực tiếp cột `gln_13`, file `data/reference/gln_registry.csv` đóng vai trò **nguồn đăng ký mã GLN chính thức** (khớp 100% với `SAP_to_GS1_Mapping.xlsx`, **10/10 mã Mod-10 = `TRUE`**) để `master_mapper.py` (Phase 4) nạp vào `governance.xref_location_gln` (3 dòng: `VN01`, `SL01`, `SL02`) và `governance.xref_partner_gln` (7 dòng: 3 NCC, 4 Khách hàng).

---

## 2. Danh mục 12 Kịch bản Lỗi cài cắm (`ERR-01` đến `ERR-12`)

Bao phủ **100% (10/10)** ca lỗi trong Project Charter cùng **2 quy tắc kiểm soát mở rộng** (`DQ-09` độ ẩm nông sản & `DQ-10` Mass Balance Gate):

| Mã kịch bản | Quy tắc kiểm soát | Ánh xạ 10 ca lỗi Charter | Bảng / File chứa lỗi (`data/raw_dirty/`) | Khóa bản ghi (`record_key`) | Giá trị lỗi (`bad_value`) | Kết quả chặn / xử lý kỳ vọng (Phase 4 & 5) |
| :---: | :---: | :--- | :--- | :--- | :--- | :--- |
| **`ERR-01`** | **`DQ-01`** | Ca lỗi #1 *(Thiếu GTIN)* | `stg_mara.csv`, `stg_marm.csv`, `stg_mean.csv` | `FG-DF-ERR-01\|PAC\|00001` | `ean11 = NULL` *(rỗng)* | Chặn nạp `xref_material_gtin` (`CRITICAL`), ghi `dq_exceptions` vì `MTART = FERT` bắt buộc GTIN. *(ROH vẫn được miễn hợp lệ).* |
| **`ERR-02`** | **`DQ-02`** | Ca lỗi #2 *(Sai Check-digit Mod-10)* | `stg_mean.csv` & `stg_handling_unit.csv` | `FG-DF-ERR-02\|PAC\|00001` & `089360123400000999\|FG-DF-RED-250G\|FG20261103R01` | GTIN `8936012340999` (`Mod10=False`) & SSCC `089360123400000999` (`Mod10=False`) | Chặn cả GTIN lỗi lẫn Pa-lét SSCC lỗi tại DQ Gate (`CRITICAL`), ghi `dq_exceptions`. |
| **`ERR-03`** | **`DQ-03`** | Ca lỗi #3 *(1 GTIN gán 2 quy cách)* | `stg_mara.csv`, `stg_marm.csv`, `stg_mean.csv` | `FG-DF-ERR-03\|PAC` & `FG-DF-ERR-03\|CS` | Cùng `ean11 = 8936012340983` (`Mod10=True`) cho cả `PAC` và `CS` | Vượt qua `DQ-02` nhưng bị `DQ-03` chặn cả 2 quy cách (`CRITICAL`) do `COUNT(DISTINCT (matnr, meinh)) > 1` cho cùng `gtin_14`. |
| **`ERR-04`** | **`DQ-04`** | Ca lỗi #4 *(Thiếu GLN kho)* | `stg_matdoc.csv` | `4900009004\|2026\|0001` & `4900009004\|2026\|0002` | `lgort = NULL` & `lgort = 'SL99'` *(chưa đăng ký GLN)* | Chặn sinh CTE Receiving (`CRITICAL`), ghi `dq_exceptions` thiếu ánh xạ `xref_location_gln`. |
| **`ERR-05`** | **`DQ-05`** | Ca lỗi #5 *(Mã lô sai GS1 AI 10)* | `stg_mch1.csv`, `stg_matdoc.csv` | `RM-DF-RED-FRESH\|RM@2026#ERR/LONGER_20_CHARS` | `charg = 'RM@2026#ERR/LONGER_20_CHARS'` *(27 ký tự, có `@`, `#`, `/`)* | Chặn tạo `can_batches` & CTE liên quan (`CRITICAL`) vì không khớp `^[A-Za-z0-9-]{1,20}$`. |
| **`ERR-06`** | **`DQ-06`** | Ca lỗi #6 *(Ngày QA < ngày nhập kho)* | `stg_mch1.csv`, `stg_matdoc.csv`, `stg_batch_qa.csv` | `RM-DF-RED-FRESH\|RM20261109ERR06` | `qa_date = 2026-11-01` < `gr_date = 2026-11-05` | Chặn chuyển lô sang `can_batches` & chặn CTE QA (`CRITICAL`), ghi `dq_exceptions`. |
| **`ERR-07`** | **`DQ-07`** | Ca lỗi #7 *(Số lượng âm)* | `stg_matdoc.csv` | `4900009007\|2026\|0001` | `erfmg = -150.000` | Chặn dòng `stg_matdoc` vào Canonical (`CRITICAL`) do vi phạm `erfmg > 0`. |
| **`ERR-08`** | **`DQ-08`** | Ca lỗi #8 *(Lệnh SX thiếu `261`)* | `stg_afko.csv`, `stg_mch1.csv`, `stg_batch_qa.csv`, `stg_matdoc.csv` | `AUFNR:10000499` (`4900009008`) | Có `Mvt 101` (`FG20261105ERR08`, 200 PAC) nhưng `0` dòng `Mvt 261` | Chặn sinh `TRANSFORMATION` CTE & chặn sinh cạnh phả hệ cho lệnh `10000499` (`CRITICAL`). |
| **`ERR-09`** | **`DQ-09`** | *Bonus Ver 3 (Độ ẩm TP ≥ 15%)* | `stg_mch1.csv`, `stg_batch_qa.csv`, `stg_likp.csv`, `stg_matdoc.csv` | `FG-DF-RED-250G\|FG20261105ERR09` (`80000599`) | `moisture_pct = 18.50%` (`>= 15.0%`) xuất giao `601` | Chặn xuất giao lô thành phẩm không đạt chuẩn độ ẩm sấy lạnh (`CRITICAL`), ghi `dq_exceptions`. |
| **`ERR-10`** | **`DQ-10`** | *Bonus NFR-05 (Lệch Mass Balance)* | `stg_afko.csv`, `stg_mch1.csv`, `stg_batch_qa.csv`, `stg_matdoc.csv` | `AUFNR:10000498` (`4900009010`) | Input `500.000 KG` ≠ Output `60` + Scrap `40` + Loss `350` = `450.000 KG` *(lệch `50.000 KG`)* | Chặn hoàn tất `TRANSFORMATION` CTE cho lệnh `10000498` (`CRITICAL`) do sai lệch > `0.001 KG`. |
| **`ERR-11`** | **`INT-01`** | Ca lỗi #9 *(Trùng Event ID / `409`)* | `integration_fault_scenarios.json` | `CTE-TRANSFORMATION-10000451::NATIONAL_TXNG` | Gửi lặp cùng `X-Idempotency-Key` | Mock API trả `HTTP 409 Conflict`; Adapter ghi `SKIPPED_409` vào `int_audit_log`, không tăng bản ghi đích. |
| **`ERR-12`** | **`INT-02`** | Ca lỗi #10 *(Lỗi dịch vụ `503`)* | `integration_fault_scenarios.json` | `CTE-SHIPPING-80000501::NATIONAL_TXNG` | Bật cờ `simulate_503 = true` trên Mock API | Mock API trả `HTTP 503`; Adapter đưa vào `int_retry_queue` (`PENDING`), tự phát lại thành `SUCCEEDED` (`201`) khi dịch vụ phục hồi. |

---

## 3. So sánh Số lượng Bản ghi 12 bảng `staging.*` (`--mode clean` vs. `--mode dirty`)

| STT | Bảng PostgreSQL (`staging.*`) | `--mode clean` (dòng) | `--mode dirty` (dòng) | Chênh lệch (`+` dòng lỗi cô lập) |
| :-: | :--- | :-: | :-: | :-: |
| 1 | `staging.stg_mara` | 6 | 9 | `+3` (`ERR-01`, `ERR-02`, `ERR-03`) |
| 2 | `staging.stg_marm` | 10 | 16 | `+6` (`PAC`/`CS` cho 3 SKU lỗi) |
| 3 | `staging.stg_mean` | 8 | 12 | `+4` (`ERR-01`, `ERR-02`, `ERR-03` × 2) |
| 4 | `staging.stg_locations` | 3 | 3 | `0` *(dòng Plant `VN01` giữ `lgort = ''`)* |
| 5 | `staging.stg_bp` | 7 | 7 | `0` |
| 6 | `staging.stg_mch1` | 11 | 16 | `+5` (`ERR-05`, `ERR-06`, `ERR-08`, `ERR-09`, `ERR-10`) |
| 7 | `staging.stg_batch_qa` | 11 | 15 | `+4` (`ERR-06`, `ERR-08`, `ERR-09`, `ERR-10`) |
| 8 | `staging.stg_ekko` | 5 | 5 | `0` |
| 9 | `staging.stg_afko` | 4 | 6 | `+2` (`10000499` `ERR-08`, `10000498` `ERR-10`) |
| 10 | `staging.stg_matdoc` | 30 | 40 | `+10` (`ERR-04`×2, `05`, `06`, `07`, `08`, `09`, `10`×3) |
| 11 | `staging.stg_likp` | 4 | 5 | `+1` (`80000599` `ERR-09`) |
| 12 | `staging.stg_handling_unit` | 4 | 5 | `+1` (`ERR-02` SSCC sai Mod-10) |
| | **TỔNG CỘNG (12 bảng)** | **103** | **139** | **`+36` dòng cài cắm lỗi cô lập** |

---

## 4. Hướng dẫn 1 lệnh Tái lập & Nạp dữ liệu CSDL (`src/seed_data.py`)

Đảm bảo PostgreSQL đang chạy trên `localhost:5432` và file `.env` đã được tạo từ `.env.example`:

```powershell
# 1. Cài đặt thư viện kết nối (nếu chưa cài)
py -m pip install psycopg2-binary python-dotenv

# 2. Tái tạo sạch 4 schemas & nạp tập dữ liệu SẠCH (103 dòng — mặc định)
py src/seed_data.py --mode clean

# 3. Tái tạo sạch 4 schemas & nạp tập dữ liệu LỖI CÀI CẮM (139 dòng — phục vụ test DQ Gate UC-02)
py src/seed_data.py --mode dirty
```
