# MÔ HÌNH STAR SCHEMA, THƯ VIỆN DAX & HƯỚNG DẪN POWER BI DESKTOP

**Dự án:** SAP-to-Vietnam Traceability Bridge (Clean Core PoC — Tổ hợp Chế biến Thanh long Long Châu, Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)`)  
**Tầng dữ liệu nguồn:** Schema `bi` trên PostgreSQL (`sql/bi_star_schema_views.sql` — 14 Views: 6 Dimensions + 8 Facts/KPIs, **0 cột `[RESTRICTED]`**)  
**Lệnh chuẩn bị dữ liệu Showcase (1 lệnh duy nhất, không cần bật `uvicorn`):**
```powershell
py -m src.prepare_bi_demo
```

---

## 1. Thiết kế Mô hình Star Schema (Power BI Model View)

### 1.1. Sơ đồ Quan hệ Star Schema (6 Dimensions ↔ 8 Facts/KPIs)

```mermaid
erDiagram
    dim_date ||--o{ fact_dq_exceptions : "detected_date"
    dim_date ||--o{ fact_cte_events : "event_date"
    dim_date ||--o{ fact_mass_balance_production : "event_date"
    dim_date ||--o{ fact_integration_audit : "synced_date"

    dim_dq_rule ||--o{ fact_dq_exceptions : "rule_id"

    dim_location ||--o{ fact_cte_events : "location_gln"
    dim_location ||--o{ fact_mass_balance_production : "location_gln"

    dim_partner ||--o{ fact_cte_events : "partner_gln"

    dim_product ||--o{ dim_batch : "matnr"
    dim_product ||--o{ fact_mass_balance_fg : "matnr"

    dim_batch ||--o{ fact_cte_events : "batch_uid"
    dim_batch ||--o{ fact_recall_trace : "fg_batch_uid"

    kpi_dq_staging_metrics {
        bigint total_staging_records
        bigint distinct_critical_records
        numeric overall_dq_pass_rate_pct
    }

    fact_retry_queue {
        bigint retry_id
        text target_system
        text status
        int retry_count
    }
```

### 1.2. Bảng Cấu hình Mối quan hệ Chuẩn trong Power BI Model View

> **Nguyên tắc vàng Star Schema:** Toàn bộ quan hệ đều là **`1 : *` (One-to-Many)** và hướng lọc **`Single`** (từ Dimension xuống Fact). **Tuyệt đối không bật `Both` (Bidirectional)** để tránh vòng lặp mơ hồ (*ambiguous path*) hoặc sai lệch ngữ cảnh lọc DAX.

| # | From (Dimension — `1`) | To (Fact — `*`) | Cardinality | Cross-Filter | Trạng thái | Ghi chú thiết kế |
|---:|---|---|:---:|:---:|:---:|---|
| 1 | `dim_date[date_key]` | `fact_dq_exceptions[detected_date]` | `1:*` | `Single` | Active | Lọc lỗi DQ theo ngày phát hiện (Trang 1) |
| 2 | `dim_dq_rule[rule_id]` | `fact_dq_exceptions[rule_id]` | `1:*` | `Single` | Active | Nối danh mục 10 quy tắc DQ (Trang 1) |
| 3 | `dim_date[date_key]` | `fact_cte_events[event_date]` | `1:*` | `Single` | Active | Trục thời gian chuỗi CTE (Trang 2) |
| 4 | `dim_location[gln_13]` | `fact_cte_events[location_gln]` | `1:*` | `Single` | Active | Lọc sự kiện theo kho `SL01`/`SL02` (Trang 2) |
| 5 | `dim_partner[gln_13]` | `fact_cte_events[partner_gln]` | `1:*` | `Single` | Active | Lọc NCC/Khách hàng trên CTE (Trang 2) |
| 6 | `dim_batch[batch_uid]` | `fact_cte_events[batch_uid]` | `1:*` | `Single` | Active | Chi tiết sự kiện theo lô (Trang 2) |
| 7 | `dim_date[date_key]` | `fact_mass_balance_production[event_date]` | `1:*` | `Single` | Active | Đối soát sản xuất theo ngày (Trang 2) |
| 8 | `dim_location[gln_13]` | `fact_mass_balance_production[location_gln]` | `1:*` | `Single` | Active | Xưởng sấy `SL02` (Trang 2) |
| 9 | `dim_product[matnr]` | `dim_batch[matnr]` | `1:*` | `Single` | Active | Nhóm lô theo SKU (Snowflake nhẹ sạch) |
| 10 | `dim_product[matnr]` | `fact_mass_balance_fg[matnr]` | `1:*` | `Single` | Active | Tồn kho & xuất giao theo SKU (Trang 2) |
| 11 | `dim_batch[batch_uid]` | `fact_recall_trace[fg_batch_uid]` | `1:*` | `Single` | Active | Trang 3 dùng `fact_recall_trace[rm_display_label]` & `[fg_display_label]` làm Slicer độc lập |
| 12 | `dim_date[date_key]` | `fact_integration_audit[synced_date]` | `1:*` | `Single` | Active | Giám sát lưu lượng API theo ngày (Trang 4) |

- **Các bảng độc lập (không cần nối quan hệ):**
  - `kpi_dq_staging_metrics`: bảng KPI 1 dòng phục vụ thẻ KPI tổng quan Trang 1.
  - `fact_retry_queue`: bảng giám sát hàng đợi thử lại & Dead Letter Queue độc lập cho Trang 4 (cùng lọc theo `target_system` qua Slicer hoặc lọc trực tiếp trên visual).

---

## 2. Thư viện Thước đo DAX Chuẩn (Copy-Paste Ready)

> **Khuyến nghị tổ chức:** Tạo 1 bảng rỗng tên **`_Measures`** (Home → Enter Data → đặt tên `_Measures` → tạo các Measure bên dưới rồi ẩn cột `Column1`), sau đó gán vào đúng **4 Display Folders** trong Model View.

### Folder `01_DQ_MDG` (Trang 1 — Data Quality & MDG Health)

```dax
Overall DQ Pass Rate % =
DIVIDE(
    SUM(kpi_dq_staging_metrics[total_staging_records])
        - SUM(kpi_dq_staging_metrics[distinct_critical_records]),
    SUM(kpi_dq_staging_metrics[total_staging_records]),
    0
)
```

```dax
Valid GTIN % =
DIVIDE(
    SUM(kpi_dq_staging_metrics[valid_fert_gtin_pairs]),
    SUM(kpi_dq_staging_metrics[total_fert_gtin_pairs]),
    0
)
```

```dax
Valid GLN % =
DIVIDE(
    SUM(kpi_dq_staging_metrics[valid_registered_glns]),
    SUM(kpi_dq_staging_metrics[total_registered_glns]),
    0
)
```

```dax
Open Critical Exceptions =
CALCULATE(
    COUNTROWS(fact_dq_exceptions),
    fact_dq_exceptions[severity] = "CRITICAL",
    fact_dq_exceptions[resolved_flag] = FALSE()
)
```

```dax
Exceptions by Rule =
COALESCE(COUNTROWS(fact_dq_exceptions), 0)
```

---

### Folder `02_Traceability` (Trang 2 — Traceability Overview & Mass Balance)

```dax
Total Raw Input KG =
SUM(fact_mass_balance_production[input_261_kg])
```

```dax
Total Dried FG Produced KG =
SUM(fact_mass_balance_fg[produced_101_kg])
```

```dax
Order Output 101 KG =
SUM(fact_mass_balance_production[output_101_kg])
```

> *Lưu ý:* Dùng `[Order Output 101 KG]` cho biểu đồ Cân đối Chặng 1 theo `fact_mass_balance_production[aufnr]` để đúng ngữ cảnh lọc từng lệnh sản xuất (`120`, `70`, `95`, `145 KG`), không dùng `[Total Dried FG Produced KG]`.

```dax
Total FG Shipped KG =
SUM(fact_mass_balance_fg[shipped_601_kg])
```

```dax
Total FG On-Hand SL02 KG =
SUM(fact_mass_balance_fg[on_hand_sl02_kg])
```

```dax
Total Scrap 551 KG =
SUM(fact_mass_balance_production[scrap_551_kg])
```

```dax
Total Process Loss KG =
SUM(fact_mass_balance_production[process_loss_kg])
```

```dax
Average Drying Yield % =
DIVIDE(
    [Total Dried FG Produced KG],
    [Total Raw Input KG],
    0
)
```

```dax
Mass Balance Max Variance KG =
VAR ProdMax =
    MAXX(fact_mass_balance_production, ABS(fact_mass_balance_production[variance_kg]))
VAR FgMax =
    MAXX(fact_mass_balance_fg, ABS(fact_mass_balance_fg[variance_kg]))
RETURN
    MAX(COALESCE(ProdMax, 0), COALESCE(FgMax, 0))
```

```dax
CTE Event Count =
DISTINCTCOUNT(fact_cte_events[event_id])
```

---

### Folder `03_Recall_Simulator` (Trang 3 — Interactive Batch Recall Simulator — CHỐNG CỘNG DỒN TRÙNG)

> **Lưu ý kiến trúc Anti-Double-Counting:** Trong kịch bản **Gộp lô `N → 1`** (như `FG20261104M01` được tạo từ 2 lô nguyên liệu `RM20261103R03` + `RM20261103W02`), bảng `fact_recall_trace` có **2 dòng** cho cùng 1 `fg_batch_uid`. Do đó, mọi thước đo khối lượng cấp lô thành phẩm **BẮT BUỘC** dùng mẫu **`SUMX(VALUES(fact_recall_trace[fg_batch_uid]), CALCULATE(MAX(...)))`** để mỗi lô thành phẩm chỉ được cộng đúng 1 lần!

```dax
Recall Affected FG Batches =
DISTINCTCOUNT(fact_recall_trace[fg_batch_uid])
```

```dax
Recall Affected Customers =
CALCULATE(
    DISTINCTCOUNT(fact_recall_trace[customer_gln]),
    NOT(ISBLANK(fact_recall_trace[customer_gln]))
)
```

```dax
Recall Affected Pallets SSCC =
CALCULATE(
    DISTINCTCOUNT(fact_recall_trace[sscc_18]),
    NOT(ISBLANK(fact_recall_trace[sscc_18]))
)
```

```dax
Recall Produced KG (No Double-Count) =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_produced_kg]))
)
```

```dax
Recall On-Hand SL02 to Quarantine KG =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_on_hand_sl02_kg]))
)
```

```dax
Recall Shipped to Market KG =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_total_shipped_kg]))
)
```

```dax
Recall Mass Balance Check % =
DIVIDE(
    [Recall On-Hand SL02 to Quarantine KG] + [Recall Shipped to Market KG],
    [Recall Produced KG (No Double-Count)],
    0
)
```

---

### Folder `04_Integration_Monitoring` (Trang 4 — Integration Monitoring)

```dax
Total API Dispatch Calls =
COUNTROWS(fact_integration_audit)
```

```dax
API Success Calls =
CALCULATE(
    COUNTROWS(fact_integration_audit),
    fact_integration_audit[sync_outcome] = "SUCCESS"
)
```

```dax
API Duplicate Blocked (409) =
CALCULATE(
    COUNTROWS(fact_integration_audit),
    fact_integration_audit[sync_outcome] = "SKIPPED_409"
)
```

```dax
API Outage Retried (503) =
CALCULATE(
    COUNTROWS(fact_integration_audit),
    fact_integration_audit[sync_outcome] = "RETRY_503"
)
```

```dax
First-Pass Call Success Rate % =
DIVIDE(
    [API Success Calls],
    [Total API Dispatch Calls],
    0
)
```

```dax
Final Unique Delivery Rate % =
VAR DeliveredUnique =
    CALCULATE(
        DISTINCTCOUNT(fact_integration_audit[idempotency_key]),
        fact_integration_audit[sync_outcome] = "SUCCESS"
    )
VAR TotalUnique =
    DISTINCTCOUNT(fact_integration_audit[idempotency_key])
RETURN
    DIVIDE(DeliveredUnique, TotalUnique, 0)
```

```dax
Retry Queue Recovery Rate % =
DIVIDE(
    CALCULATE(
        COUNTROWS(fact_retry_queue),
        fact_retry_queue[status] = "SUCCEEDED"
    ),
    COUNTROWS(fact_retry_queue),
    0
)
```

```dax
Dead Letter Queue Count =
COALESCE(
    CALCULATE(
        COUNTROWS(fact_retry_queue),
        fact_retry_queue[status] = "DEAD_LETTER"
    ),
    0
)
```

---

## 3. Bảng Giá trị KPI Đối chứng (Verified trên PostgreSQL — `py -m src.prepare_bi_demo`)

Khi bạn dựng xong 4 trang Power BI Desktop ở Ngày 17–18, toàn bộ thẻ KPI và biểu đồ phải khớp chính xác **100%** với bảng đối chứng trích từ PostgreSQL dưới đây:

### 3.1. Trang 1 — Data Quality & MDG Health (`--mode dirty`)

| Thước đo DAX | Giá trị chuẩn đối chứng | Ghi chú kiểm tra |
|---|---:|---|
| `[Overall DQ Pass Rate %]` | **`88.49%`** | `(139 - 16) / 139` *(chuyển `--mode clean` sẽ là `100.00%`)* |
| `[Valid GTIN %]` | **`57.14%`** | `8 / 14` cặp `FERT (PAC/CS)` hợp lệ Mod-10 |
| `[Valid GLN %]` | **`100.00%`** | `10 / 10` GLN (`3` kho + `7` đối tác) hợp lệ |
| `[Open Critical Exceptions]` | **`16`** | Phủ trọn **10/10** quy tắc `DQ-01`..`DQ-10` |

### 3.2. Trang 2 — Traceability Overview & Mass Balance

| Thước đo DAX | Giá trị chuẩn đối chứng | Ghi chú kiểm tra |
|---|---:|---|
| `[Total Raw Input KG]` | **`3,600.000 KG`** | 4 lệnh SX (`10000451..10000454`) |
| `[Total Dried FG Produced KG]` | **`430.000 KG`** | 6 lô thành phẩm (`FERT`) |
| `[Total FG Shipped KG]` | **`250.000 KG`** | 4 chuyến giao (`80000501..80000504`) |
| `[Total FG On-Hand SL02 KG]` | **`180.000 KG`** | Gồm cả 2 lô còn nguyên kho (`FG20261103R02` 60 KG, `FG20261105W01` 85 KG) |
| `[Total Scrap 551 KG]` | **`275.000 KG`** | Vỏ gọt bỏ, quả dập (`Mvt 551`) |
| `[Total Process Loss KG]` | **`2,895.000 KG`** | Bay hơi ẩm công đoạn sấy lạnh |
| `[Average Drying Yield %]` | **`11.94%`** | `430 / 3,600` |
| `[Mass Balance Max Variance KG]` | **`0.000 KG`** | Cân đối tuyệt đối cả Chặng 1 (`4/4`) và Chặng 2 (`6/6`) |
| `[CTE Event Count]` | **`33`** | `5 RECEIVING`, `11 QA`, `4 TRANSFORMATION`, `9 PACKING_TRANSFER`, `4 SHIPPING` |

### 3.3. Trang 3 — Interactive Batch Recall Simulator (Kiểm chứng Anti-Double-Counting)

| Kịch bản chọn Slicer (`rm_display_label`) | `[Recall Affected FG Batches]` | `[Recall Produced KG (No Double-Count)]` | `[Recall On-Hand SL02 to Quarantine KG]` | `[Recall Shipped to Market KG]` | `[Recall Affected Customers]` | `[Recall Affected Pallets SSCC]` | `[Recall Mass Balance Check %]` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Không lọc (Tất cả)** | **`6`** | **`430.000 KG`** | **`180.000 KG`** | **`250.000 KG`** | **`4`** | **`4`** | **`100.00%`** |
| **Test A — Tách lô `1 → N`:** Chọn `RM20261101R01 (VN-LAOT-0045)` | **`2`** (`R01`, `R02`) | **`120.000 KG`** | **`70.000 KG`** (`10 + 60`) | **`50.000 KG`** | **`1`** (`CUS-VN-001`) | **`1`** | **`100.00%`** |
| **Test B — Gộp lô `N → 1`:** Chọn đồng thời `RM20261103R03` + `RM20261103W02` | **`1`** (`M01`) | **`70.000 KG`** *(KHÔNG phải 140!)* | **`10.000 KG`** | **`60.000 KG`** | **`1`** (`CUS-VN-004`) | **`1`** | **`100.00%`** |

### 3.4. Trang 4 — Integration Monitoring

| Thước đo DAX | Giá trị chuẩn đối chứng | Ghi chú kiểm tra |
|---|---:|---|
| `[Total API Dispatch Calls]` | **`86`** | `47 SUCCESS + 33 RETRY_503 + 6 SKIPPED_409` |
| `[API Success Calls]` | **`47`** | `8 VNPC + 33 NATIONAL_TXNG + 6 E_LABEL` |
| `[API Duplicate Blocked (409)]` | **`6`** | Replay có kiểm soát trên `E_LABEL` |
| `[API Outage Retried (503)]` | **`33`** | Sự cố giả lập `NATIONAL_TXNG` |
| `[First-Pass Call Success Rate %]` | **`54.65%`** | `47 / 86` lượt gọi trực tiếp thành công |
| `[Final Unique Delivery Rate %]` | **`100.00%`** | **`47 / 47`** khóa định danh duy nhất đã đồng bộ hoàn tất |
| `[Retry Queue Recovery Rate %]` | **`100.00%`** | **`33 / 33`** hàng đợi phục hồi sang `SUCCEEDED` |
| `[Dead Letter Queue Count]` | **`0`** | Không có bản ghi chết kẹt |

---

## 4. Hướng dẫn Kết nối Power BI Desktop tới PostgreSQL (`localhost:5432`)

Thực hiện tuần tự 7 bước sau trên **Power BI Desktop** (Windows):

1. **Chuẩn bị dữ liệu mới nhất trên PostgreSQL:** Mở PowerShell tại thư mục gốc dự án và chạy:
   ```powershell
   py -m src.prepare_bi_demo
   ```
2. **Mở kết nối PostgreSQL trong Power BI Desktop:**
   - Chọn **Home → Get Data → More... → Database → PostgreSQL database → Connect**.
   - **Server:** `localhost:5432`
   - **Database:** `sap_traceability_bridge`
   - **Data Connectivity mode:** Chọn **`Import`** (nhanh, hỗ trợ đầy đủ DAX & lưu trọn dữ liệu trong `.pbix`).
3. **Đăng nhập Database Credentials:**
   - Chọn tab **Database** (bên trái).
   - **User name:** `sap_bridge_user`
   - **Password:** mật khẩu trong file `.env` cục bộ (`changeme_local_only`).
   - Nếu Power BI báo cảnh báo mã hóa SSL cục bộ (*Encrypted connection not supported*), bấm **OK** để kết nối unencrypted trên `localhost`.
4. **Chọn đúng 14 Views trong schema `bi`:**
   - Trong hộp thoại **Navigator**, tích chọn đủ 14 đối tượng bắt đầu bằng tiền tố **`bi.`** (`bi.dim_date`, `bi.dim_product`, `bi.dim_batch`, `bi.dim_partner`, `bi.dim_location`, `bi.dim_dq_rule`, `bi.fact_dq_exceptions`, `bi.kpi_dq_staging_metrics`, `bi.fact_cte_events`, `bi.fact_mass_balance_production`, `bi.fact_mass_balance_fg`, `bi.fact_recall_trace`, `bi.fact_integration_audit`, `bi.fact_retry_queue`).
   - **KHÔNG** chọn các bảng trong `staging.*` để giữ mô hình sạch và tuyệt đối không tải dữ liệu giá thương mại.
5. **Kiểm tra kiểu dữ liệu chuỗi (Transform Data — BẮT BUỘC):**
   - Bấm **Transform Data** (mở Power Query Editor).
   - Đổi tên bảng gọn lại (bỏ tiền tố `bi ` nếu Power BI tự thêm).
   - **QUAN TRỌNG:** Kiểm tra các cột mã định danh GS1 (`gtin_14`, `pac_gtin_14`, `cs_gtin_14`, `fg_gtin_14`, `carton_gtin_14`, `gln_13`, `location_gln`, `partner_gln`, `customer_gln`, `sscc_18`) và mã chứng từ (`aufnr`, `vbeln`, `sap_doc_ref`) phải có biểu tượng **`ABC` (Text)**. Nếu Power Query tự nhận diện nhầm thành `123` (Whole Number), hãy đổi lại ngay sang **Text** và thay thế bước *Changed Type* để **không bị mất chữ số `0` ở đầu** (`08936012340013`, `089360123400000013`)!
   - Bấm **Close & Apply**.
6. **Thiết lập Star Schema (Model View):**
   - Vào **Model View**, tắt hoặc xóa mọi quan hệ tự động nhận diện sai (nhất là quan hệ `Both` / `Many-to-Many`), rồi thiết lập đúng **12 quan hệ `1:*` (`Single`)** theo Bảng 1.2 ở trên.
   - Đánh dấu bảng `dim_date` là **Mark as date table** (cột `date_key`).
7. **Tạo bảng `_Measures` & copy toàn bộ DAX:**
   - Copy từng công thức DAX ở Mục 2 vào bảng `_Measures`, phân vào 4 Display Folders (`01_DQ_MDG`, `02_Traceability`, `03_Recall_Simulator`, `04_Integration_Monitoring`), định dạng `%` (2 chữ số thập phân) cho các measure phần trăm và `#,0.000` cho các measure khối lượng `KG`, sau đó đối chiếu 100% số liệu với Bảng Mục 3 trước khi thiết kế giao diện ở Ngày 17–18.
