# KIẾN TRÚC ERD 2 LỚP — STAGING & CANONICAL (POSTGRESQL 16)

**Mã tài liệu:** `DOC-P2-02`  
**Phiên bản:** 1.0 (Tích hợp đầy đủ 3 tinh chỉnh kiến trúc từ Lead Architect)  
**Giai đoạn:** Phase 2 — Data Architecture & Governance  
**Sơ đồ Draw.io đi kèm:** [`docs/assets/ERD_Staging_Canonical.drawio`](../assets/ERD_Staging_Canonical.drawio) *(23 bảng, 4 Schema PostgreSQL 16, Crow's Foot notation)*  
**Tham chiếu đồng bộ:** [`01_Data_Dictionary.md`](01_Data_Dictionary.md) & [`SAP_to_GS1_Mapping.xlsx`](SAP_to_GS1_Mapping.xlsx)

---

## 1. Tổng quan kiến trúc 4 Schema PostgreSQL 16 (Data Flow Overview)

Cơ sở dữ liệu PostgreSQL 16 của **SAP-to-Vietnam Traceability Bridge** được phân tách thành **4 schema độc lập (tổng cộng 23 bảng)** vận hành theo luồng dữ liệu **1 chiều (Unidirectional Clean Core Pipeline)**, cô lập hoàn toàn dữ liệu thô chưa kiểm chứng khỏi dữ liệu sạch chuẩn GS1/TCVN:

```text
[1. SCHEMA: staging (12 bảng)]         --> Dữ liệu thô SAP-style (Logical Refs, không ép cứng Physical FK)
              │
              ▼  (Chạy dq_validator.py + master_mapper.py)
[2. SCHEMA: governance (4 bảng)]       --> 3 bảng Cross-Ref (GTIN-14, GLN-13) + dq_exceptions (chặn 100% lỗi)
              │
              ▼  (Chạy event_mapper.py — chỉ bản ghi PASS mới đi tiếp)
[3. SCHEMA: canonical (5 bảng)]        --> Mô hình chuẩn GS1/TCVN 12850, Đồ thị phả hệ N–N & Mass Balance (Physical FK)
              │
              ▼  (Chạy destination_adapter.py — tách Public 7 trường vs Internal 9 trường)
[4. SCHEMA: integration (2 bảng)]      --> Hàng đợi Retry Queue (503) & Audit Log (UID + lưu >= 12th sau HSD)
```

| Schema | Số bảng | Kiểu quan hệ | Vai trò kiến trúc |
| :--- | :---: | :---: | :--- |
| **`staging`** | **12** | **Logical Reference** *(nét đứt)* | Mô phỏng 1:1 bảng SAP S/4HANA (`MARA`, `MARM`, `MEAN`, `T001W/L`, `LFA1/KNA1`, `MCH1`, `AUSP`, `EKKO`, `AFKO`, `MATDOC`, `LIKP`, `VEKP`). Không khóa cứng Physical FK để nạp trơn tru 100% tập lỗi `raw_dirty/` trước khi DQ Gate kiểm lọc. |
| **`governance`** | **4** | **Physical FK / UNIQUE** *(nét liền)* | Tầng quản trị MDG (`xref_material_gtin`, `xref_location_gln`, `xref_partner_gln`) và nhật ký ngoại lệ chất lượng dữ liệu (`dq_exceptions`). |
| **`canonical`** | **5** | **Physical FK** *(nét liền)* | Nguồn chân lý duy nhất (*Single Source of Truth*) cho truy xuất nguồn gốc: `can_batches`, `can_cte_events`, `can_cte_event_items`, `can_batch_genealogy` (đồ thị N–N) và `can_handling_units` (`SSCC-18`). |
| **`integration`** | **2** | **Physical FK** *(nét liền)* | Tầng tích hợp chịu lỗi: `int_retry_queue` (`HTTP 503`) và `int_audit_log` (lưu `Idempotency Key`, `HTTP 409`, mã UID GS1 Digital Link và mốc lưu trữ `>= HSD + 12 tháng`). |

---

## 2. ERD Lớp 1 — Source ERP Staging Schema (`staging` — 12 bảng)

> **Quy ước ký hiệu:** Mọi đường nối giữa 12 bảng `stg_*` dưới đây dùng **nét đứt (`..`)** thể hiện **Logical Relationship** (tham chiếu nghiệp vụ SAP nhưng không ép cứng Physical FK tại DDL Phase 3 để đón được toàn bộ tập `raw_dirty/`).  
> Khóa chính của `stg_handling_unit` được chuẩn hóa là composite PK **`(exidv_sscc, matnr, charg)`** nhằm hỗ trợ 1 Pa-lét chứa nhiều SKU hoặc nhiều lô. Các trường `[RESTRICTED]` (`unit_price_vnd`, `contract_value_vnd`) bị cấm tuyệt đối trên API công khai.

```mermaid
erDiagram
    stg_mara {
        VARCHAR_40 matnr PK "MARA-MATNR"
        VARCHAR_200 maktx "Ten SP"
        VARCHAR_10 mtart "ROH / FERT"
        VARCHAR_10 meins "KG / PAC"
        BOOLEAN xchpf "Batch Managed"
        NUMERIC_12_3 ntgew "Net Weight KG"
        VARCHAR_10 gewei "KG"
    }

    stg_marm {
        VARCHAR_40 matnr PK "Logical FK -> stg_mara"
        VARCHAR_10 meinh PK "PAC / CS"
        NUMERIC_12_3 umrez "1 / 20"
        NUMERIC_12_3 umren "1"
    }

    stg_mean {
        VARCHAR_40 matnr PK "Logical FK -> stg_mara"
        VARCHAR_10 meinh PK "PAC / CS"
        VARCHAR_5 lfnum PK "00001"
        VARCHAR_18 ean11 "GTIN-13/14 (NULL allowed for DQ test)"
        VARCHAR_5 eantp "HE / IC"
        BOOLEAN is_main_gtin
    }

    stg_locations {
        VARCHAR_10 werks PK "VN01"
        VARCHAR_10 lgort PK "'' / SL01 / SL02"
        VARCHAR_200 loc_name
        VARCHAR_20 loc_type "PLANT / SLOC"
        VARCHAR_300 address
    }

    stg_bp {
        VARCHAR_20 partner_code PK "SUP-LA-001.. / CUS-VN-001.."
        VARCHAR_20 partner_type PK "SUPPLIER / CUSTOMER"
        VARCHAR_200 partner_name
        VARCHAR_100 region
        VARCHAR_300 address
    }

    stg_mch1 {
        VARCHAR_40 matnr PK "Logical FK -> stg_mara"
        VARCHAR_30 charg PK "Batch (>20 allowed for DQ test)"
        VARCHAR_10 werks "VN01"
        DATE hsdat "NSX / Harvest Date"
        DATE vfdat "HSD / Expiry Date"
        VARCHAR_20 lifnr "Logical FK -> stg_bp"
        VARCHAR_30 licha "Supplier Batch"
    }

    stg_batch_qa {
        VARCHAR_40 matnr PK "Logical FK -> stg_mch1"
        VARCHAR_30 charg PK "Logical FK -> stg_mch1"
        DATE qa_date "DQ: qa_date >= gr_date"
        VARCHAR_20 qa_status "PASSED / FAILED / PENDING"
        VARCHAR_30 puc_code "Z_PUC_CODE"
        VARCHAR_30 cert_std "VietGAP / GlobalGAP"
        NUMERIC_5_2 moisture_pct "Z_MOISTURE_PCT (<15% FG)"
        NUMERIC_5_2 brix_deg "Z_BRIX_DEG"
    }

    stg_ekko {
        VARCHAR_20 ebeln PK "PO Number"
        VARCHAR_20 lifnr "Logical FK -> stg_bp"
        DATE po_date
        NUMERIC_14_2 unit_price_vnd "[RESTRICTED] Gia mua NL"
    }

    stg_afko {
        VARCHAR_20 aufnr PK "10000451..10000454"
        VARCHAR_10 werks "VN01"
        VARCHAR_10 lgort "SL02"
        DATE order_date
        NUMERIC_12_3 planned_output_kg
        NUMERIC_12_3 process_loss_kg "Hao hut bay hoi am"
        VARCHAR_20 order_status "TECO / REL"
    }

    stg_matdoc {
        VARCHAR_20 mblnr PK "MatDoc No"
        CHAR_4 mjahr PK "2026"
        VARCHAR_4 zeile PK "Item Line"
        DATE budat "Posting Date"
        DATE bldat "Doc Date"
        CHAR_3 bwart "101 / 311 / 261 / 551 / 601"
        VARCHAR_40 matnr "Logical FK -> stg_mara"
        VARCHAR_10 werks "VN01"
        VARCHAR_10 lgort "SL01 / SL02 (NULL for DQ test)"
        VARCHAR_10 umlgo "Target SLoc (311)"
        VARCHAR_30 charg "Logical FK -> stg_mch1"
        NUMERIC_12_3 erfmg "Qty (<=0 for DQ test)"
        VARCHAR_10 erfme "KG / PAC / CS"
        VARCHAR_20 ebeln "Logical FK -> stg_ekko"
        VARCHAR_20 aufnr "Logical FK -> stg_afko"
        VARCHAR_20 vbeln "Logical FK -> stg_likp"
        VARCHAR_20 lifnr "Logical FK -> stg_bp"
        VARCHAR_20 kunnr "Logical FK -> stg_bp"
    }

    stg_likp {
        VARCHAR_20 vbeln PK "80000501..80000504"
        VARCHAR_20 kunnr "Logical FK -> stg_bp"
        DATE delivery_date
        VARCHAR_10 werks "VN01"
        VARCHAR_10 lgort "SL02"
        NUMERIC_16_2 contract_value_vnd "[RESTRICTED] Gia tri HD"
    }

    stg_handling_unit {
        CHAR_18 exidv_sscc PK "VEKP-EXIDV (SSCC-18)"
        VARCHAR_40 matnr PK "Logical FK -> stg_mara"
        VARCHAR_30 charg PK "Logical FK -> stg_mch1"
        VARCHAR_20 vbeln "Logical FK -> stg_likp"
        VARCHAR_10 pack_uom "CS"
        NUMERIC_12_3 pack_qty "So thung"
        NUMERIC_12_3 net_weight_kg
        TIMESTAMPTZ packing_ts
    }

    %% Logical Relationships (dashed '..')
    stg_mara ||..o{ stg_marm : "UoM conversions"
    stg_mara ||..o{ stg_mean : "EAN/GTIN (FERT)"
    stg_mara ||..o{ stg_mch1 : "batches"
    stg_mara ||..o{ stg_matdoc : "referenced by"
    stg_mch1 ||..o| stg_batch_qa : "QA classification"
    stg_mch1 ||..o{ stg_matdoc : "batch movements"
    stg_mch1 ||..o{ stg_handling_unit : "packed into HU"
    stg_locations ||..o{ stg_matdoc : "SL01/SL02 location"
    stg_locations ||..o{ stg_afko : "production plant/SLoc"
    stg_bp ||..o{ stg_ekko : "supplier PO"
    stg_bp ||..o{ stg_likp : "customer delivery"
    stg_ekko ||..o{ stg_matdoc : "GR 101 ref"
    stg_afko ||..o{ stg_matdoc : "GI 261 / Scrap 551 / GR 101"
    stg_likp ||..o{ stg_matdoc : "GI 601 ref"
    stg_likp ||..o{ stg_handling_unit : "pallets shipped"
```

---

## 3. ERD Lớp 2 — Governance, Canonical & Integration Schemas (`governance` + `canonical` + `integration` — 11 bảng)

> **Quy ước ký hiệu:** Mọi mối quan hệ giữa các bảng sạch trong `canonical` và `integration` được vẽ bằng **nét liền (`--`)** đại diện cho **Physical Foreign Key** sẽ được thực thi chặt chẽ bằng DDL ở Phase 3.  
> Đặc biệt, bảng `can_batches` liên kết **2 đường FK độc lập** sang `can_batch_genealogy` (`parent_batch_uid` và `child_batch_uid`) để biểu diễn đồ thị có hướng **N–N** (hỗ trợ đồng thời Tách lô `1→N` và Gộp lô `N→1`) cho truy vấn đệ quy `WITH RECURSIVE`.

```mermaid
erDiagram
    xref_material_gtin {
        VARCHAR_40 matnr PK
        VARCHAR_10 meinh PK "PAC / CS"
        CHAR_14 gtin_14 UK "Leading-zero preserved"
        VARCHAR_10 gtin_type "GTIN-13 / GTIN-14"
        BOOLEAN is_valid_mod10 "CHECK = true"
    }

    xref_location_gln {
        VARCHAR_10 werks PK "VN01"
        VARCHAR_10 lgort PK "'' / SL01 / SL02"
        CHAR_13 gln_13 UK "Mod-10 Valid"
    }

    xref_partner_gln {
        VARCHAR_20 partner_type PK "SUPPLIER / CUSTOMER"
        VARCHAR_20 partner_code PK
        CHAR_13 gln_13 UK "Mod-10 Valid"
    }

    dq_exceptions {
        BIGSERIAL exception_id PK
        UUID run_id
        VARCHAR_20 rule_id "DQ-01..DQ-10"
        VARCHAR_15 severity "CRITICAL / WARNING"
        VARCHAR_60 source_table
        VARCHAR_120 record_key
        VARCHAR_60 field_name
        TEXT bad_value
        TEXT error_message
        TIMESTAMPTZ detected_at
        BOOLEAN resolved_flag
    }

    can_batches {
        VARCHAR_80 batch_uid PK "MATNR#CHARG"
        VARCHAR_40 matnr
        CHAR_14 gtin_14 "NULL only for ROH; NOT NULL for FERT"
        VARCHAR_20 batch_ai10 "GS1 AI 10 (<=20 chars)"
        VARCHAR_10 mtart "ROH / FERT"
        DATE hsdat "AI 11"
        DATE vfdat "AI 17"
        DATE retention_until_date "vfdat + 12 months"
        VARCHAR_30 puc_code
        VARCHAR_30 cert_std
        NUMERIC_5_2 moisture_pct
        VARCHAR_20 qa_status
        VARCHAR_20 recall_status "ACTIVE / RECALLED"
        TEXT recall_reason
    }

    can_cte_events {
        VARCHAR_64 event_id PK
        VARCHAR_128 idempotency_key UK
        VARCHAR_30 cte_type "5 CTE types"
        TIMESTAMPTZ event_ts
        CHAR_13 location_gln FK "-> xref_location_gln.gln_13"
        CHAR_13 partner_gln FK "-> xref_partner_gln.gln_13"
        VARCHAR_20 sap_doc_type
        VARCHAR_40 sap_doc_ref
        VARCHAR_15 sap_bwart
        DATE retention_until_date ">= HSD + 12m"
    }

    can_cte_event_items {
        BIGSERIAL item_id PK
        VARCHAR_64 event_id FK "-> can_cte_events"
        VARCHAR_20 item_role "INPUT/OUTPUT/SCRAP/PROCESS_LOSS/MOVED/SHIPPED"
        VARCHAR_80 batch_uid FK "-> can_batches (NULL allowed for PROCESS_LOSS)"
        CHAR_14 gtin_14
        CHAR_18 sscc_18
        NUMERIC_12_3 qty_entry
        VARCHAR_10 uom_entry
        NUMERIC_12_3 qty_kg "SSOT for Mass Balance"
    }

    can_batch_genealogy {
        BIGSERIAL edge_id PK
        VARCHAR_80 parent_batch_uid FK "-> can_batches (Raw Batch)"
        VARCHAR_80 child_batch_uid FK "-> can_batches (Finished Batch)"
        VARCHAR_20 aufnr "10000451..10000454"
        VARCHAR_64 event_id FK "-> can_cte_events"
        NUMERIC_7_6 allocation_ratio "Ty trong phan bo (sum=1.0)"
        NUMERIC_12_3 allocated_input_kg "Khong cong don trung"
        NUMERIC_12_3 allocated_output_kg
        NUMERIC_12_3 allocated_scrap_kg
        NUMERIC_12_3 allocated_process_loss_kg
    }

    can_handling_units {
        BIGSERIAL hu_item_id PK
        CHAR_18 sscc_18 "GS1 AI 00"
        CHAR_14 carton_gtin_14 FK "-> xref_material_gtin.gtin_14"
        VARCHAR_80 batch_uid FK "-> can_batches"
        VARCHAR_20 vbeln
        CHAR_13 customer_gln FK "-> xref_partner_gln.gln_13"
        NUMERIC_12_3 carton_qty
        NUMERIC_12_3 net_weight_kg
    }

    int_retry_queue {
        BIGSERIAL retry_id PK
        VARCHAR_64 event_id FK "-> can_cte_events"
        VARCHAR_30 target_system "VNPC / NATIONAL_TXNG / E_LABEL"
        VARCHAR_128 idempotency_key
        JSONB payload_json "Sanitized payload"
        INTEGER retry_count
        INTEGER max_retries
        TIMESTAMPTZ next_retry_at
        VARCHAR_20 status "PENDING / SUCCEEDED / DEAD_LETTER"
        TEXT last_error
    }

    int_audit_log {
        BIGSERIAL audit_id PK
        VARCHAR_64 event_id FK "-> can_cte_events (NULL for Recall Alert)"
        VARCHAR_30 target_system "VNPC / NATIONAL_TXNG / E_LABEL"
        VARCHAR_128 idempotency_key
        INTEGER http_status "200 / 201 / 409 / 503"
        VARCHAR_20 sync_outcome "SUCCESS / SKIPPED_409 / RETRY_503 / FAILED"
        VARCHAR_255 returned_uid_link "GS1 Digital Link UID"
        JSONB request_payload_sanitized
        TIMESTAMPTZ synced_at
        DATE retention_until_date ">= HSD + 12m"
    }

    %% Physical Foreign Key Relationships (solid '--')
    xref_material_gtin ||--o{ can_batches : "gtin_14 (FERT)"
    xref_material_gtin ||--o{ can_handling_units : "carton_gtin_14"
    xref_location_gln ||--o{ can_cte_events : "location_gln (Where)"
    xref_partner_gln ||--o{ can_cte_events : "partner_gln (Who)"
    xref_partner_gln ||--o{ can_handling_units : "customer_gln"

    can_cte_events ||--|{ can_cte_event_items : "event_id (1:N items)"
    can_batches ||--o{ can_cte_event_items : "batch_uid (nullable for PROCESS_LOSS)"

    can_batches ||--o{ can_batch_genealogy : "parent_batch_uid (Forward N-N)"
    can_batches ||--o{ can_batch_genealogy : "child_batch_uid (Backward N-N)"
    can_cte_events ||--o{ can_batch_genealogy : "event_id (Transformation CTE)"

    can_batches ||--o{ can_handling_units : "batch_uid (Aggregation)"

    can_cte_events ||--o{ int_retry_queue : "event_id (503 failover)"
    can_cte_events ||--o{ int_audit_log : "event_id (append-only audit)"
```

---

## 4. Bảng đặc tả quan hệ & 4 Quyết định thiết kế cốt lõi

### 4.1. Bảng tổng hợp các mối quan hệ trọng yếu

| STT | Bảng Cha (Parent) | Bảng Con (Child) | Cardinality | Loại ràng buộc | Ý nghĩa nghiệp vụ & Kiểm soát |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 1 | `staging.stg_mara` | `stg_marm`, `stg_mean`, `stg_mch1`, `stg_matdoc` | `1 : N` | **Logical** *(nét đứt)* | Tham chiếu danh mục vật tư SAP; giữ mềm ở Staging để đón được tập lỗi `raw_dirty/` (thiếu/sai GTIN, số lượng âm...). |
| 2 | `staging.stg_mch1` | `stg_batch_qa`, `stg_handling_unit` | `1 : 1` / `1 : N` | **Logical** *(nét đứt)* | Gắn kết quả kiểm định QA (`AUSP`) và thông tin xếp Pa-lét (`VEKP`) theo cặp `(matnr, charg)`. |
| 3 | `staging.stg_afko` | `staging.stg_matdoc` | `1 : N` | **Logical** *(nét đứt)* | Gom nhóm chứng từ `261` (Input), `551` (Scrap) và `101` (Output) theo khóa `aufnr` (`10000451`..`10000454`). |
| 4 | `governance.xref_material_gtin` | `canonical.can_batches`, `canonical.can_handling_units` | `1 : N` | **Physical FK** *(nét liền)* | Bảo đảm mọi lô `FERT` và thùng đóng gói trên Pa-lét đều gắn mã `gtin_14` chuẩn `CHAR(14)` đã qua kiểm định Mod-10. |
| 5 | `governance.xref_location_gln` & `xref_partner_gln` | `canonical.can_cte_events`, `canonical.can_handling_units` | `1 : N` | **Physical FK** *(nét liền)* | Bảo đảm mọi sự kiện CTE và Pa-lét giao hàng đều có `GLN-13` hợp lệ ở chiều KDE "Where" và "Who". |
| 6 | `canonical.can_cte_events` | `canonical.can_cte_event_items` | `1 : N` | **Physical FK** *(nét liền)* | 1 sự kiện CTE (đặc biệt `TRANSFORMATION`) chứa nhiều dòng chi tiết (`INPUT`, `OUTPUT`, `SCRAP`, `PROCESS_LOSS`) — nguồn duy nhất tính **Mass Balance**. |
| 7 | `canonical.can_batches` | `canonical.can_batch_genealogy` *(qua 2 FK: `parent_batch_uid`, `child_batch_uid`)* | **`N : M`** *(qua bảng cạnh)* | **Physical FK** *(nét liền)* | Biểu diễn đồ thị phả hệ lô có hướng đa cấp, hỗ trợ trọn vẹn **Tách lô (1→N)** và **Gộp lô (N→1)** cho truy vấn đệ quy `WITH RECURSIVE`. |
| 8 | `canonical.can_batches` | `canonical.can_handling_units` | `1 : N` | **Physical FK** *(nét liền)* | Gắn lô thành phẩm (`batch_uid`) vào cấu trúc phân cấp `SSCC-18` → `GTIN-14` → `Batch` phục vụ khoanh vùng thu hồi theo Pa-lét. |
| 9 | `canonical.can_cte_events` | `integration.int_retry_queue` & `integration.int_audit_log` | `1 : N` | **Physical FK** *(nét liền)* | Truy vết toàn bộ lịch sử đồng bộ (`200/201`, `409`, `503`), hàng đợi retry và mã **UID GS1 Digital Link** trả về cho từng sự kiện CTE. |

---

### 4.2. Bốn quyết định thiết kế kiến trúc cốt lõi (Architecture Decision Records)

1. **Tách biệt Logical Reference (`staging`) vs. Physical Foreign Key (`governance` / `canonical` / `integration`):**
   - Nếu áp cứng Physical FK và CHECK constraint ngay ở schema `staging`, hệ thống sẽ bị vỡ lỗi SQL ngay khi nạp tập dữ liệu bẩn `data/raw_dirty/` (ví dụ bản ghi thiếu kho `lgort`, thiếu GTIN hoặc sai mã lô) và không thể chạy trình diễn **Data Quality Gate (`UC-02`)** hay ghi log ra Power BI Trang 1.
   - Giữ `staging` ở mức **Logical Reference** và siết chặt **Physical FK** ở `governance`, `canonical`, `integration` mô phỏng chính xác kiến trúc *Landing Zone → MDG DQ Gate → Clean Canonical Core* trong các dự án tích hợp SAP doanh nghiệp.

2. **Dùng bảng cạnh có hướng N–N (`can_batch_genealogy`) thay vì thiết kế quan hệ 1:1 sai bản chất:**
   - Trong dây chuyền thanh long sấy Thuận Mỹ, cùng 1 lô thanh long ruột đỏ có thể tách ra cả gói 250g lẫn 500g (**Tách lô 1→N**), và sản phẩm `FG-DF-MIX-500G` phối trộn từ 2 lô ruột đỏ + ruột trắng (**Gộp lô N→1**).
   - Một cột `parent_batch_uid` đơn lẻ trên `can_batches` không thể lưu nhiều cha cho cùng 1 con. Bảng cạnh `(parent_batch_uid, child_batch_uid, aufnr)` giải quyết triệt để quan hệ **N–N** và cho phép thực thi cả **Backward Tracing** lẫn **Forward Tracking** chỉ trong **1 câu truy vấn `WITH RECURSIVE`**.

3. **Quy tắc chống cộng dồn trùng (Anti-Double-Counting) giữa `can_cte_event_items` và `can_batch_genealogy`:**
   - Với lệnh sản xuất N–N (ví dụ 2 Input × 2 Output tạo ra 4 cạnh trên bảng cạnh), nếu đặt nguyên tổng khối lượng lệnh SX lên từng cạnh rồi `SUM()` trực tiếp ở SQL hoặc Power BI DAX sẽ dẫn tới **nhân đôi / nhân bốn sai lệch Mass Balance**.
   - **Quy tắc khóa cứng:**
     - **Nguồn chuẩn duy nhất (SSOT) cho Mass Balance** là `canonical.can_cte_event_items`: mỗi dòng `INPUT` (`261`), `OUTPUT` (`101`), `SCRAP` (`551`) và `PROCESS_LOSS` (cho phép `batch_uid IS NULL` ở cấp lệnh sản xuất) xuất hiện **đúng 1 lần** trên mỗi lệnh `AUFNR`.
     - Bảng `canonical.can_batch_genealogy` chỉ phục vụ **duyệt đồ thị phả hệ & phân bổ tỷ trọng** thông qua `allocation_ratio` (tổng tỷ trọng trên 1 lệnh = `1.000000`) và các cột `allocated_*_kg` đã phân bổ tuyến tính, bảo đảm `SUM(allocated_input_kg)` trên các cạnh luôn khớp chính xác tổng lệnh SX, không bao giờ lặp số tổng.

4. **Bảo toàn số `0` đầu của mã GS1 (`CHAR(14)` / `CHAR(13)` / `CHAR(18)`) & Tách biệt `SSCC-18` khỏi `MARA`:**
   - Tuyệt đối không lưu `GTIN`, `GLN`, `SSCC` dưới kiểu `BIGINT` hay `NUMERIC` vì sẽ đánh mất chữ số `0` đầu của `GTIN-13` đã pad sang 14 ký tự (`08936012340013`) và `SSCC-18` bắt đầu bằng Extension Digit `0` (`089360123400000013`). Kiểu chuỗi cố định `CHAR(14)`, `CHAR(13)`, `CHAR(18)` bảo toàn nguyên vẹn định dạng chuẩn GS1 ở cả PostgreSQL, FastAPI và Power BI.
   - `GTIN-13/14` nằm tại Master Data (`stg_mean` → `xref_material_gtin`), còn `SSCC-18` tách hoàn toàn sang Handling Unit giao dịch (`stg_handling_unit` với composite PK `(exidv_sscc, matnr, charg)` → `can_handling_units`), chuẩn 100% nghiệp vụ SAP MM/LE-HU.
