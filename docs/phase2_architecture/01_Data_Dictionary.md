# DATA DICTIONARY & MASTER DATA INVENTORY (POSTGRESQL 16)

**Mã tài liệu:** `DOC-P2-01`  
**Phiên bản:** 1.0 (Khóa cứng Master Data Baseline cho Phase 2–7)  
**Giai đoạn:** Phase 2 — Data Architecture & Governance  
**Workbook ánh xạ đi kèm:** [`docs/phase2_architecture/SAP_to_GS1_Mapping.xlsx`](SAP_to_GS1_Mapping.xlsx) *(5 sheets, đã kiểm chứng 100% Mod-10 = True)*

---

## 1. Master Data Inventory (Baseline khóa cứng cho Phase 2–7)

Toàn bộ danh mục dữ liệu chủ dưới đây sử dụng tiền tố doanh nghiệp GS1 Việt Nam `893601234` (nhà máy chế biến) và các tiền tố `893` độc lập cho đối tác; **100% mã `GTIN-13`, `GTIN-14`, `GLN-13` và `SSCC-18` đều đã kiểm chứng hợp lệ thuật toán Mod-10** và lưu dưới dạng chuỗi cố định (`CHAR(14)`, `CHAR(13)`, `CHAR(18)`) để không bao giờ bị mất số `0` đầu.

### 1.1. Tổ chức nội bộ (`T001W` / `T001L` — 1 Plant + 2 Storage Locations)

| Cấp tổ chức | Plant (`WERKS`) | SLoc (`LGORT`) | Tên đơn vị (Tổ hợp Thuận Mỹ, Tây Ninh (Long An cũ)) | Mã `GLN-13` (`CHAR(13)`) | Mod-10 |
| :---: | :---: | :---: | :--- | :---: | :---: |
| **Plant** | `VN01` | — | Tổ hợp Chế biến Thanh long Long Châu — xã Thuận Mỹ, tỉnh Tây Ninh (Long An cũ) | `8936012349009` | `TRUE` |
| **SLoc** | `VN01` | `SL01` | Cụm Tiếp nhận, Sơ chế & Kho mát Thuận Mỹ | `8936012349016` | `TRUE` |
| **SLoc** | `VN01` | `SL02` | Khu Chế biến sâu & Kho thành phẩm HACCP Thuận Mỹ | `8936012349023` | `TRUE` |

### 1.2. Nhà cung cấp (`LFA1` — 3 Nhà vườn / HTX)

| Mã NCC (`LIFNR`) | Tên Nhà cung cấp | Địa bàn | Mã `GLN-13` (`CHAR(13)`) | Chứng nhận (`Z_CERT_STD`) | Mã vùng trồng (`Z_PUC_CODE`) | Mod-10 |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| `SUP-LA-001` | HTX Thanh long Thuận Mỹ | Xã Thuận Mỹ, tỉnh Tây Ninh (Long An cũ) | `8936021010013` | `GlobalGAP` | `VN-LAOT-0045` | `TRUE` |
| `SUP-LA-002` | Nông trại Thanh long An Lục Long (Dương Xuân Hội cũ) | Xã An Lục Long, Tỉnh Tây Ninh (xã Dương Xuân Hội, huyện Châu Thành, Long An cũ) | `8936021020012` | `VietGAP` | `VN-LAOT-0112` | `TRUE` |
| `SUP-LA-003` | Tổ hợp tác Thanh long Tầm Vu | Xã Tầm Vu, Tỉnh Tây Ninh (Long An cũ) | `8936021030011` | `GlobalGAP` | `VN-LAOT-0208` | `TRUE` |

### 1.3. Khách hàng / Nhà phân phối (`KNA1` — 4 Đối tác phân phối)

| Mã KH (`KUNNR`) | Tên Khách hàng / Nhà phân phối | Khu vực giao hàng | Mã `GLN-13` (`CHAR(13)`) | Mod-10 |
| :---: | :--- | :--- | :---: | :---: |
| `CUS-VN-001` | Hệ thống Siêu thị Xanh Miền Nam | Phường Tân Mỹ, TP. Hồ Chí Minh (Quận 7 cũ) | `8936032010019` | `TRUE` |
| `CUS-VN-002` | Chuỗi Thực phẩm Sạch Bách Hóa Việt | Phường Bình Thạnh, TP. Hồ Chí Minh (Quận Bình Thạnh cũ) | `8936032020018` | `TRUE` |
| `CUS-VN-003` | Công ty TNHH Phân phối Nông sản Hà Nội | Phường Long Biên, TP. Hà Nội (Quận Long Biên cũ) | `8936032030017` | `TRUE` |
| `CUS-VN-004` | Công ty Xuất nhập khẩu Nông sản Mekong | Cảng Cát Lái, Phường Cát Lái, TP. Hồ Chí Minh (TP. Thủ Đức cũ) | `8936032040016` | `TRUE` |

### 1.4. Nguyên liệu tươi (`ROH` — 2 Nguyên liệu chính theo dõi Batch Genealogy & Mass Balance)

> **Quy tắc MDG theo `MTART`:** Thanh long tươi (`ROH`, mua theo `KG` từ nhà vườn) quản lý theo `MATNR + CHARG + Z_PUC_CODE`, **không bắt buộc gán GTIN**. Dung dịch ngâm ($K_2S_2O_5$, Vitamin C) và túi nhôm hút chân không thuộc nhóm *Bulk / Non-batch material*, nằm ngoài đồ thị phả hệ MVP.

| Mã NL (`MATNR`) | Mô tả vật tư | `MTART` | `MEINS` | `XCHPF` | `GTIN` |
| :---: | :--- | :---: | :---: | :---: | :---: |
| `RM-DF-RED-FRESH` | Thanh long tươi ruột đỏ (nguyên liệu sấy) | `ROH` | `KG` | `true` | *Không bắt buộc (`ROH`)* |
| `RM-DF-WHT-FRESH` | Thanh long tươi ruột trắng (nguyên liệu sấy) | `ROH` | `KG` | `true` | *Không bắt buộc (`ROH`)* |

### 1.5. Thành phẩm & Quy cách thương mại (`FERT` — 4 SKU × 2 cấp `PAC` / `CS` = 8 mã GTIN)

| Mã SKU (`MATNR`) | Mô tả thành phẩm | Cấp ĐVT (`MEINH`) | Quy đổi (`UMREZ`/`UMREN`) | Khối lượng tịnh (`KG`) | `MEAN-EAN11` (Raw) | Chuẩn hóa `gtin_14` (`CHAR(14)`) | `EANTP` | Mod-10 |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `FG-DF-RED-250G` | Thanh long sấy lạnh ruột đỏ gói 250g | `PAC` | `1 / 1` | `0.250` | `8936012340013` | `08936012340013` | `HE` (GTIN-13) | `TRUE` |
| `FG-DF-RED-250G` | Thùng 20 gói — Đỏ 250g | `CS` | `20 / 1` | `5.000` | `18936012340010` | `18936012340010` | `IC` (GTIN-14) | `TRUE` |
| `FG-DF-RED-500G` | Thanh long sấy lạnh ruột đỏ gói 500g | `PAC` | `1 / 1` | `0.500` | `8936012340020` | `08936012340020` | `HE` (GTIN-13) | `TRUE` |
| `FG-DF-RED-500G` | Thùng 20 gói — Đỏ 500g | `CS` | `20 / 1` | `10.000` | `18936012340027` | `18936012340027` | `IC` (GTIN-14) | `TRUE` |
| `FG-DF-WHT-250G` | Thanh long sấy lạnh ruột trắng gói 250g | `PAC` | `1 / 1` | `0.250` | `8936012340037` | `08936012340037` | `HE` (GTIN-13) | `TRUE` |
| `FG-DF-WHT-250G` | Thùng 20 gói — Trắng 250g | `CS` | `20 / 1` | `5.000` | `18936012340034` | `18936012340034` | `IC` (GTIN-14) | `TRUE` |
| `FG-DF-MIX-500G` | Thanh long sấy lạnh thập cẩm Đỏ-Trắng gói 500g *(Gộp lô N→1)* | `PAC` | `1 / 1` | `0.500` | `8936012340044` | `08936012340044` | `HE` (GTIN-13) | `TRUE` |
| `FG-DF-MIX-500G` | Thùng 20 gói — Thập cẩm Đỏ-Trắng 500g | `CS` | `20 / 1` | `10.000` | `18936012340041` | `18936012340041` | `IC` (GTIN-14) | `TRUE` |

### 1.6. Quy tắc sinh Handling Unit Pa-lét (`VEKP-EXIDV` → `SSCC-18`)

- **Bản chất kiến trúc:** `SSCC-18` (**GS1 AI 00**) là mã định danh **instance** sinh động cho từng Pa-lét tại bước đóng gói/giao hàng ở `SL02`, tách biệt hoàn toàn khỏi `MARA`/`MEAN`.
- **Cấu trúc 18 chữ số (`CHAR(18)`):** `Extension Digit (0)` + `GS1 Company Prefix (893601234 — 9 số)` + `Serial Reference (7 số tăng dần)` + `Mod-10 Check Digit (1 số)`.
- **4 mã mẫu đã kiểm chứng Mod-10:** `089360123400000013` (`VBELN 80000501` → `CUS-VN-001`), `089360123400000020` (`80000502` → `CUS-VN-002`), `089360123400000037` (`80000503` → `CUS-VN-003`), `089360123400000044` (`80000504` → `CUS-VN-004`).

---

## 2. Lớp 1 — Source ERP Staging Tables (Schema `staging` — 12 bảng)

> Mọi bảng trong schema `staging` được thiết kế tương thích 1:1 với bảng chuẩn **SAP S/4HANA** và **SAP OData APIs** (`API_PRODUCT_SRV`, `API_BATCH_SRV` / `API_CLFN_BATCH_SRV`, `API_MATERIAL_DOCUMENT_SRV`, `API_BUSINESS_PARTNER`, `API_HANDLING_UNIT_SRV`). Bảng Staging **cố ý cho phép lưu dữ liệu thô** (chưa áp constraint quá chặt về Mod-10/QA Date) để tập `raw_dirty/` nạp vào được và để **Data Quality Gate (Lớp 2)** phát hiện, chặn lỗi và ghi `dq_exceptions`.

### 2.1. `staging.stg_mara` — Material Master (`MARA`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `matnr` | `VARCHAR(40)` | **PK** | `MARA-MATNR` | Mã vật tư nội bộ ERP (`ROH`/`FERT`) |
| `maktx` | `VARCHAR(200)` | `NOT NULL` | `MAKT-MAKTX` | Tên sản phẩm (Public — Trường #1 NĐ 37) |
| `mtart` | `VARCHAR(10)` | `NOT NULL` | `MARA-MTART` | `ROH` hoặc `FERT` (quyết định quy tắc bắt buộc GTIN) |
| `meins` | `VARCHAR(10)` | `NOT NULL` | `MARA-MEINS` | Base UoM (`KG` cho `ROH`, `PAC` cho `FERT`) |
| `xchpf` | `BOOLEAN` | `NOT NULL` | `MARA-XCHPF` | Cờ quản lý lô (`true` cho toàn bộ 2 NL & 4 SKU MVP) |
| `ntgew` | `NUMERIC(12,3)` | `NOT NULL` | `MARA-NTGEW` | Khối lượng tịnh quy đổi về `KG` cho Mass Balance |
| `gewei` | `VARCHAR(10)` | `NOT NULL` | `MARA-GEWEI` | Đơn vị khối lượng (`KG`) |

### 2.2. `staging.stg_marm` — Units of Measure Conversion (`MARM`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `matnr` | `VARCHAR(40)` | **PK**, FK → `stg_mara` | `MARM-MATNR` | Mã vật tư |
| `meinh` | `VARCHAR(10)` | **PK** | `MARM-MEINH` | Alternative UoM (`PAC`, `CS`) |
| `umrez` | `NUMERIC(12,3)` | `NOT NULL` | `MARM-UMREZ` | Tử số quy đổi (`1` cho `PAC`, `20` cho `CS`) |
| `umren` | `NUMERIC(12,3)` | `NOT NULL` | `MARM-UMREN` | Mẫu số quy đổi (`1`) |

### 2.3. `staging.stg_mean` — Material GTIN / EAN (`MEAN`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `matnr` | `VARCHAR(40)` | **PK**, FK → `stg_mara` | `MEAN-MATNR` | Mã SKU `FERT` |
| `meinh` | `VARCHAR(10)` | **PK** | `MEAN-MEINH` | Cấp đóng gói (`PAC` hoặc `CS`) |
| `lfnum` | `VARCHAR(5)` | **PK** | `MEAN-LFNUM` | Số thứ tự bản ghi EAN (`00001`) |
| `ean11` | `VARCHAR(18)` | `NULL` *(để test thiếu GTIN)* | `MEAN-EAN11` | Chuỗi GTIN thô; DQ Gate kiểm tra Not Null (với `FERT`), Mod-10 & chống 1 GTIN gán 2 quy cách |
| `eantp` | `VARCHAR(5)` | `NULL` | `MEAN-EANTP` | `HE` (GTIN-13) / `IC` (GTIN-14) |
| `is_main_gtin` | `BOOLEAN` | `NOT NULL` | `HPEAN` | `true` cho `PAC`, `false` cho `CS` |

### 2.4. `staging.stg_locations` — Plant & Storage Locations (`T001W` / `T001L`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `werks` | `VARCHAR(10)` | **PK** | `T001W-WERKS` | Mã Plant (`VN01`) |
| `lgort` | `VARCHAR(10)` | **PK** *(rỗng `''` cho cấp Plant)* | `T001L-LGORT` | Mã Kho (`SL01`, `SL02`, hoặc `''` cấp Plant) |
| `loc_name` | `VARCHAR(200)` | `NOT NULL` | `T001W-NAME1` / `T001L-LGOBE` | Tên địa điểm (Public — Trường #3 NĐ 37) |
| `loc_type` | `VARCHAR(20)` | `NOT NULL` | — | `PLANT` hoặc `SLOC` |
| `address` | `VARCHAR(300)` | `NOT NULL` | `ADRC` | Địa chỉ Tổ hợp Thuận Mỹ, Tây Ninh (Long An cũ) |

### 2.5. `staging.stg_bp` — Business Partners (`LFA1` / `KNA1` / `BUT000`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `partner_code` | `VARCHAR(20)` | **PK** | `LFA1-LIFNR` / `KNA1-KUNNR` | `SUP-LA-001..003`, `CUS-VN-001..004` |
| `partner_type` | `VARCHAR(20)` | **PK** | `BUT000-RLTYP` | `SUPPLIER` hoặc `CUSTOMER` |
| `partner_name` | `VARCHAR(200)` | `NOT NULL` | `NAME1` | Tên đối tác (Internal/Regulator) |
| `region` | `VARCHAR(100)` | `NOT NULL` | `REGIO` | Tỉnh/Thành phố (Tây Ninh (Long An cũ), TP.HCM, Hà Nội) |
| `address` | `VARCHAR(300)` | `NOT NULL` | `STRAS` | Địa chỉ đối tác |

### 2.6. `staging.stg_mch1` — Batch Master (`MCH1` / `MCHA`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `matnr` | `VARCHAR(40)` | **PK**, FK → `stg_mara` | `MCH1-MATNR` | Mã vật tư |
| `werks` | `VARCHAR(10)` | `NOT NULL` | `MCHA-WERKS` | Plant `VN01` |
| `charg` | `VARCHAR(30)` | **PK** *(cho phép > 20 để test DQ)* | `MCH1-CHARG` | DQ Gate chặn nếu > 20 ký tự hoặc chứa ký tự đặc biệt (AI 10) |
| `hsdat` | `DATE` | `NOT NULL` | `MCH1-HSDAT` | Ngày thu hoạch / sản xuất (AI 11 — Public #5) |
| `vfdat` | `DATE` | `NOT NULL` | `MCH1-VFDAT` | Hạn sử dụng (AI 17 — Public #6; tính `retention_until_date`) |
| `lifnr` | `VARCHAR(20)` | `NULL` | `MCH1-LIFNR` | Mã NCC (bắt buộc cho Raw Batch) |
| `licha` | `VARCHAR(30)` | `NULL` | `MCH1-LICHA` | Mã lô nhà vườn (`BatchBySupplier`) |

### 2.7. `staging.stg_batch_qa` — QA & Batch Classification (`AUSP` / `QA32` — `API_BATCH_SRV` & `API_CLFN_BATCH_SRV`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `matnr` | `VARCHAR(40)` | **PK** | `MCH1-MATNR` | Khóa ngoại composite `(matnr, charg)` → `stg_mch1` |
| `charg` | `VARCHAR(30)` | **PK** | `MCH1-CHARG` | Số lô được kiểm định |
| `qa_date` | `DATE` | `NOT NULL` | `QALS-PAENDTERM` | DQ Gate chặn nếu `qa_date < gr_date` |
| `qa_status` | `VARCHAR(20)` | `NOT NULL` | `LOBM_UDCODE` / `Z_QA_STATUS` | `PASSED`, `FAILED`, `PENDING` |
| `puc_code` | `VARCHAR(30)` | `NULL` | `AUSP` (`Z_PUC_CODE`) | Mã số vùng trồng (bắt buộc trên Raw Batch — Public #4) |
| `cert_std` | `VARCHAR(30)` | `NULL` | `AUSP` (`Z_CERT_STD`) | `VietGAP` / `GlobalGAP` (Public #7) |
| `moisture_pct` | `NUMERIC(5,2)` | `NULL` | `AUSP` (`Z_MOISTURE_PCT`) | Độ ẩm (%) — bắt buộc `< 15.00` trên Finished Batch `SL02` |
| `brix_deg` | `NUMERIC(5,2)` | `NULL` | `AUSP` (`Z_BRIX_DEG`) | Độ ngọt Brix đo đầu vào tại `SL01` (Internal/Regulator) |

### 2.8. `staging.stg_ekko` — Purchase Order Header (`EKKO`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `ebeln` | `VARCHAR(20)` | **PK** | `EKKO-EBELN` | Số đơn đặt hàng PO (VD: `4500001001`) |
| `lifnr` | `VARCHAR(20)` | `NOT NULL` | `EKKO-LIFNR` | Mã nhà cung cấp |
| `po_date` | `DATE` | `NOT NULL` | `EKKO-BEDAT` | Ngày tạo PO |
| `unit_price_vnd` | `NUMERIC(14,2)` | `NOT NULL` | `EKPO-NETPR` | **[RESTRICTED — Nhạy cảm thương mại]** Giá mua nguyên liệu; dùng kiểm chứng bị lọc sạch 100% ở Phase 5 |

### 2.9. `staging.stg_afko` — Production Order Header (`AFKO`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `aufnr` | `VARCHAR(20)` | **PK** | `AFKO-AUFNR` | Mã Lệnh sản xuất dạng số chuẩn SAP (`10000451`..`10000454`) |
| `werks` | `VARCHAR(10)` | `NOT NULL` | `AUFK-WERKS` | Plant `VN01` |
| `lgort` | `VARCHAR(10)` | `NOT NULL` | `AFPO-LGORT` | Khu chế biến `SL02` |
| `order_date` | `DATE` | `NOT NULL` | `AFKO-GSTRP` | Ngày mở lệnh sản xuất |
| `planned_output_kg` | `NUMERIC(12,3)` | `NOT NULL` | `AFKO-GAMNG` | Sản lượng thành phẩm kế hoạch (`KG`) |
| `process_loss_kg` | `NUMERIC(12,3)` | `NOT NULL` | *Routing Evaporation* | Hao hụt bay hơi ẩm khi sấy lạnh (`KG`) phục vụ cân đối Mass Balance |
| `order_status` | `VARCHAR(20)` | `NOT NULL` | `JEST` (`TECO`/`REL`) | Trạng thái lệnh sản xuất (`TECO` = Technical Complete) |

### 2.10. `staging.stg_matdoc` — Material Documents (`MATDOC`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `mblnr` | `VARCHAR(20)` | **PK** | `MATDOC-MBLNR` | Số chứng từ vật tư (VD: `4900001001`) |
| `mjahr` | `CHAR(4)` | **PK** | `MATDOC-MJAHR` | Năm chứng từ (`2026`) |
| `zeile` | `VARCHAR(4)` | **PK** | `MATDOC-ZEILE` | Dòng chứng từ (`0001`, `0002`...) |
| `budat` | `DATE` | `NOT NULL` | `MATDOC-BUDAT` | Posting Date (KDE "When") |
| `bldat` | `DATE` | `NOT NULL` | `MATDOC-BLDAT` | Document Date |
| `bwart` | `CHAR(3)` | `NOT NULL` | `MATDOC-BWART` | Movement Type: `101`, `311`, `261`, `551`, `601` |
| `matnr` | `VARCHAR(40)` | `NOT NULL` | `MATDOC-MATNR` | Mã vật tư |
| `werks` | `VARCHAR(10)` | `NOT NULL` | `MATDOC-WERKS` | Plant `VN01` |
| `lgort` | `VARCHAR(10)` | `NULL` *(để test thiếu kho)* | `MATDOC-LGORT` | SLoc phát sinh (`SL01` / `SL02`) |
| `umlgo` | `VARCHAR(10)` | `NULL` | `MATDOC-UMLGO` | SLoc đích khi `bwart = '311'` (`SL02`) |
| `charg` | `VARCHAR(30)` | `NULL` | `MATDOC-CHARG` | Số lô phát sinh giao dịch |
| `erfmg` | `NUMERIC(12,3)` | `NOT NULL` | `MATDOC-ERFMG` | Số lượng (DQ Gate chặn nếu `<= 0`) |
| `erfme` | `VARCHAR(10)` | `NOT NULL` | `MATDOC-ERFME` | ĐVT nhập liệu (`KG`, `PAC`, `CS`) |
| `ebeln` | `VARCHAR(20)` | `NULL` | `MATDOC-EBELN` | Số PO (khi `101` nhập NL) |
| `aufnr` | `VARCHAR(20)` | `NULL` | `MATDOC-AUFNR` | Số Production Order (gom `261` + `551` + `101`) |
| `vbeln` | `VARCHAR(20)` | `NULL` | `MATDOC-VBELN_IM` | Số Outbound Delivery (khi `601` xuất bán) |
| `lifnr` | `VARCHAR(20)` | `NULL` | `MATDOC-LIFNR` | Mã NCC (chiều nhận) |
| `kunnr` | `VARCHAR(20)` | `NULL` | `MATDOC-KUNNR` | Mã Khách hàng (chiều xuất) |

### 2.11. `staging.stg_likp` — Outbound Delivery Header (`LIKP`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `vbeln` | `VARCHAR(20)` | **PK** | `LIKP-VBELN` | Số lệnh giao hàng (VD: `80000501`..`80000504`) |
| `kunnr` | `VARCHAR(20)` | `NOT NULL` | `LIKP-KUNNR` | Mã khách hàng nhận hàng |
| `delivery_date` | `DATE` | `NOT NULL` | `LIKP-WADAT_IST` | Ngày xuất giao thực tế |
| `werks` | `VARCHAR(10)` | `NOT NULL` | `LIPS-WERKS` | Plant `VN01` |
| `lgort` | `VARCHAR(10)` | `NOT NULL` | `LIPS-LGORT` | Kho xuất `SL02` |
| `contract_value_vnd` | `NUMERIC(16,2)` | `NOT NULL` | *SD Pricing* | **[RESTRICTED — Nhạy cảm thương mại]** Giá trị hợp đồng giao hàng; bị lọc sạch khỏi API công khai |

### 2.12. `staging.stg_handling_unit` — Handling Unit Pa-lét (`VEKP` / `VEPO`)
> **Composite PK chuẩn hóa:** `(exidv_sscc, matnr, charg)` — hỗ trợ 1 Pa-lét chứa nhiều SKU hoặc nhiều lô mà không lỗi trùng khóa.

| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Trường SAP gốc | Ghi chú DQ / Privacy |
| :--- | :--- | :---: | :--- | :--- |
| `exidv_sscc` | `CHAR(18)` | **PK** *(composite)* | `VEKP-EXIDV` | Mã **SSCC-18** sinh động cho từng Pa-lét tại `SL02` |
| `matnr` | `VARCHAR(40)` | **PK** *(composite)*, Logical FK → `stg_mara` | `VEPO-MATNR` | Mã SKU thành phẩm trên Pa-lét |
| `charg` | `VARCHAR(30)` | **PK** *(composite)*, Logical FK → `stg_mch1` | `VEPO-CHARG` | Lô thành phẩm xếp trên Pa-lét |
| `vbeln` | `VARCHAR(20)` | Logical FK → `stg_likp` | `VEKP-VBELN_GEN` | Lệnh giao hàng gắn Pa-lét |
| `pack_uom` | `VARCHAR(10)` | `NOT NULL` | `VEPO-ALTME` | Quy cách xếp trên Pa-lét (`CS` — Thùng 20 gói) |
| `pack_qty` | `NUMERIC(12,3)` | `NOT NULL` | `VEPO-VEMNG` | Số lượng thùng (`CS`) trên Pa-lét |
| `net_weight_kg` | `NUMERIC(12,3)` | `NOT NULL` | `VEKP-NTGEW` | Khối lượng tịnh Pa-lét (`KG`) |
| `packing_ts` | `TIMESTAMPTZ` | `NOT NULL` | `VEKP-ERDAT`/`ERZET` | Thời điểm đóng gói & sinh SSCC |

---

## 3. Lớp 2 — Data Governance & Cross-Reference Tables (Schema `governance` — 4 bảng)

### 3.1. `governance.xref_material_gtin`
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `matnr` | `VARCHAR(40)` | **PK** | Mã SKU `FERT` từ SAP |
| `meinh` | `VARCHAR(10)` | **PK** | Cấp đóng gói (`PAC` hoặc `CS`) |
| `gtin_14` | **`CHAR(14)`** | **UNIQUE**, `NOT NULL` | Chuỗi 14 ký tự cố định (left-pad `0` cho GTIN-13) — đảm bảo không mất số `0` đầu và chống 1 GTIN gán 2 quy cách |
| `gtin_type` | `VARCHAR(10)` | `NOT NULL` | `GTIN-13` hoặc `GTIN-14` |
| `is_valid_mod10` | `BOOLEAN` | `NOT NULL` (`CHECK = true`) | Đã vượt qua kiểm chứng chữ số kiểm tra Mod-10 |

### 3.2. `governance.xref_location_gln`
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `werks` | `VARCHAR(10)` | **PK** | Mã Plant (`VN01`) |
| `lgort` | `VARCHAR(10)` | **PK** | Mã SLoc (`''`, `SL01`, `SL02`) |
| `gln_13` | **`CHAR(13)`** | **UNIQUE**, `NOT NULL` | Mã định danh địa điểm toàn cầu GS1 GLN-13 hợp lệ Mod-10 |

### 3.3. `governance.xref_partner_gln`
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `partner_type` | `VARCHAR(20)` | **PK** | `SUPPLIER` hoặc `CUSTOMER` |
| `partner_code` | `VARCHAR(20)` | **PK** | `SUP-LA-001..003`, `CUS-VN-001..004` |
| `gln_13` | **`CHAR(13)`** | **UNIQUE**, `NOT NULL` | Mã định danh đối tác GS1 GLN-13 hợp lệ Mod-10 |

### 3.4. `governance.dq_exceptions`
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `exception_id` | `BIGSERIAL` | **PK** | Khóa chính tự tăng |
| `run_id` | `UUID` | `NOT NULL` | Mã định danh phiên chạy `dq_validator.py` |
| `rule_id` | `VARCHAR(20)` | `NOT NULL` | Mã quy tắc vi phạm (VD: `DQ-01`..`DQ-10`) |
| `severity` | `VARCHAR(15)` | `NOT NULL` | `CRITICAL` (chặn tuyệt đối) / `WARNING` |
| `source_table` | `VARCHAR(60)` | `NOT NULL` | Tên bảng Staging phát sinh lỗi |
| `record_key` | `VARCHAR(120)` | `NOT NULL` | Khóa bản ghi lỗi (VD: `FG-DF-RED-250G|PAC`) |
| `field_name` | `VARCHAR(60)` | `NOT NULL` | Cột vi phạm (`ean11`, `charg`, `qa_date`...) |
| `bad_value` | `TEXT` | `NULL` | Giá trị lỗi thực tế bị chặn |
| `error_message` | `TEXT` | `NOT NULL` | Mô tả lỗi nghiệp vụ rõ ràng cho Data Steward |
| `detected_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Thời điểm phát hiện |
| `resolved_flag` | `BOOLEAN` | `NOT NULL DEFAULT false` | Trạng thái khắc phục bởi Data Steward |

---

## 4. Lớp 3 — Canonical Traceability & Integration Tables (Schemas `canonical` & `integration` — 7 bảng)

### 4.1. `canonical.can_batches` — Chuẩn hóa Lô & Tuân thủ NĐ 37/372
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `batch_uid` | `VARCHAR(80)` | **PK** | Khóa định danh chuẩn hóa (`MATNR || '#' || CHARG`) |
| `matnr` | `VARCHAR(40)` | `NOT NULL` | Mã vật tư SAP |
| `gtin_14` | **`CHAR(14)`** | `NULL` *(chỉ `NULL` với `ROH`)* | Mã GTIN-14 chuẩn hóa (bắt buộc `NOT NULL` với `FERT`) |
| `batch_ai10` | `VARCHAR(20)` | `NOT NULL` | Mã lô chuẩn GS1 AI (10) (≤ 20 ký tự, không ký tự đặc biệt) |
| `mtart` | `VARCHAR(10)` | `NOT NULL` | `ROH` hoặc `FERT` |
| `hsdat` | `DATE` | `NOT NULL` | Ngày thu hoạch / sản xuất (AI 11) |
| `vfdat` | `DATE` | `NOT NULL` | Hạn sử dụng (AI 17) |
| `retention_until_date` | `DATE` | `NOT NULL` | Tự động tính `= vfdat + INTERVAL '12 months'` (Điều 52 NĐ 37) |
| `puc_code` | `VARCHAR(30)` | `NULL` | Mã số vùng trồng (từ Raw Batch / kế thừa khi truy xuất) |
| `cert_std` | `VARCHAR(30)` | `NULL` | `VietGAP` / `GlobalGAP` |
| `moisture_pct` | `NUMERIC(5,2)` | `NULL` | Độ ẩm đo kiểm (`< 15.00` cho Finished Batch) |
| `qa_status` | `VARCHAR(20)` | `NOT NULL` | `PASSED` / `FAILED` / `PENDING` |
| `recall_status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'ACTIVE'` | `ACTIVE` hoặc `RECALLED` (Điều 52–53 NĐ 37) |
| `recall_reason` | `TEXT` | `NULL` | Nội dung cảnh báo hiển thị trên Nhãn điện tử khi thu hồi |

### 4.2. `canonical.can_cte_events` — Header Sự kiện trọng yếu (TCVN 12850)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `event_id` | `VARCHAR(64)` | **PK** | Mã sự kiện CTE duy nhất |
| `idempotency_key` | `VARCHAR(128)` | **UNIQUE**, `NOT NULL` | Khóa chống trùng lặp sinh từ chứng từ SAP (`MBLNR`/`AUFNR`/`EXIDV`) |
| `cte_type` | `VARCHAR(30)` | `NOT NULL` | `RECEIVING`, `QA_OBSERVATION`, `TRANSFORMATION`, `PACKING_TRANSFER`, `SHIPPING` |
| `event_ts` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm sự kiện (KDE "When") |
| `location_gln` | **`CHAR(13)`** | `NOT NULL` | GLN-13 địa điểm phát sinh (`SL01`/`SL02`/`VN01` — KDE "Where") |
| `partner_gln` | **`CHAR(13)`** | `NULL` | GLN-13 đối tác (Supplier/Customer — KDE "Who") |
| `sap_doc_type` | `VARCHAR(20)` | `NOT NULL` | `PO`, `QA`, `PROD_ORDER`, `MATDOC_311`, `HU_PACK`, `DELIVERY` |
| `sap_doc_ref` | `VARCHAR(40)` | `NOT NULL` | Số chứng từ SAP (`EBELN`, `AUFNR`, `VBELN`, `MBLNR` — KDE "Why") |
| `sap_bwart` | `VARCHAR(15)` | `NULL` | Movement Type (`101`, `311`, `261/551/101`, `601`) |
| `retention_until_date` | `DATE` | `NOT NULL` | Mốc lưu trữ ≥ `max(vfdat) + 12 months` |

### 4.3. `canonical.can_cte_event_items` — Chi tiết đa dòng hỗ trợ N–N
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `item_id` | `BIGSERIAL` | **PK** | Khóa chính tự tăng |
| `event_id` | `VARCHAR(64)` | FK → `can_cte_events` | Liên kết về sự kiện CTE |
| `item_role` | `VARCHAR(20)` | `NOT NULL` | `INPUT`, `OUTPUT`, `SCRAP`, `PROCESS_LOSS`, `MOVED`, `SHIPPED` |
| `batch_uid` | `VARCHAR(80)` | FK → `can_batches`, **`NULL` *(chỉ cho phép `NULL` khi `item_role = 'PROCESS_LOSS'` ở cấp lệnh SX)*** | Lô hàng tham gia sự kiện (nguồn chuẩn duy nhất SSOT cho Mass Balance) |
| `gtin_14` | **`CHAR(14)`** | `NULL` | GTIN-14 chuẩn hóa (với `FERT`) |
| `sscc_18` | **`CHAR(18)`** | `NULL` | Mã Pa-lét SSCC-18 (khi Packing/Shipping) |
| `qty_entry` | `NUMERIC(12,3)` | `NOT NULL` | Số lượng theo ĐVT gốc |
| `uom_entry` | `VARCHAR(10)` | `NOT NULL` | ĐVT gốc (`KG`, `PAC`, `CS`) |
| `qty_kg` | `NUMERIC(12,3)` | `NOT NULL` | Số lượng quy đổi chuẩn **`KG`** phục vụ Mass Balance |

### 4.4. `canonical.can_batch_genealogy` — Đồ thị Phả hệ Lô có hướng N–N (`WITH RECURSIVE`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `edge_id` | `BIGSERIAL` | **PK** | Khóa chính cạnh đồ thị |
| `parent_batch_uid` | `VARCHAR(80)` | **FK** → `can_batches`, `NOT NULL` | Lô đầu vào (Raw Batch) |
| `child_batch_uid` | `VARCHAR(80)` | **FK** → `can_batches`, `NOT NULL` | Lô đầu ra (Finished Batch) |
| `aufnr` | `VARCHAR(20)` | `NOT NULL` | Lệnh sản xuất (`10000451`..`10000454`) |
| `event_id` | `VARCHAR(64)` | **FK** → `can_cte_events` | Sự kiện `TRANSFORMATION` tương ứng |
| `allocation_ratio` | `NUMERIC(7,6)` | `NOT NULL` | Tỷ trọng phân bổ tuyến tính trên cạnh (tổng trên 1 lệnh `aufnr` = `1.000000`, chống cộng dồn trùng) |
| `allocated_input_kg` | `NUMERIC(12,3)` | `NOT NULL` | Khối lượng nguyên liệu đã phân bổ cho cạnh (`KG`, không lặp số tổng lệnh SX) |
| `allocated_output_kg` | `NUMERIC(12,3)` | `NOT NULL` | Khối lượng thành phẩm đã phân bổ cho cạnh (`KG`) |
| `allocated_scrap_kg` | `NUMERIC(12,3)` | `NOT NULL` | Phế phẩm vật lý (`Mvt 551`) đã phân bổ cho cạnh (`KG`) |
| `allocated_process_loss_kg` | `NUMERIC(12,3)` | `NOT NULL` | Hao hụt bay hơi ẩm khi sấy lạnh đã phân bổ cho cạnh (`KG`) |

> **Quyết định kiến trúc cốt lõi (Tại sao KHÔNG dùng quan hệ 1:1 giữa Raw Batch và Finished Batch):**  
> Trong thực tế chế biến thanh long sấy, 1 lô nguyên liệu tươi có thể **Tách lô (1→N)** thành đồng thời gói 250g và gói 500g, trong khi sản phẩm thập cẩm `FG-DF-MIX-500G` bắt buộc **Gộp lô (N→1)** từ cả thanh long ruột đỏ và ruột trắng vào cùng 1 mẻ sấy. Nếu thiết kế cột `parent_batch_id` trực tiếp trên bảng `can_batches` (quan hệ 1:1 hoặc 1:N cứng), hệ thống sẽ **không thể biểu diễn Gộp lô N→1** và sai lệch hoàn toàn Mass Balance. Bảng cạnh có hướng `can_batch_genealogy` với cặp `(parent_batch_uid, child_batch_uid, aufnr)` giải quyết triệt để quan hệ **N–N** và cho phép truy vấn hai chiều **Backward / Forward** chỉ bằng **1 câu lệnh `WITH RECURSIVE`**.

### 4.5. `canonical.can_handling_units` — Phân cấp Aggregation (`SSCC-18` → `GTIN-14` → `Batch`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `hu_item_id` | `BIGSERIAL` | **PK** | Khóa chính tự tăng |
| `sscc_18` | **`CHAR(18)`** | `NOT NULL` | Mã Pa-lét SSCC-18 (GS1 AI 00) |
| `carton_gtin_14` | **`CHAR(14)`** | `NOT NULL` | Mã Thùng 20 gói (`GTIN-14`) xếp trên Pa-lét |
| `batch_uid` | `VARCHAR(80)` | **FK** → `can_batches` | Lô thành phẩm bên trong |
| `vbeln` | `VARCHAR(20)` | `NOT NULL` | Lệnh giao hàng (`80000501`..`80000504`) |
| `customer_gln` | **`CHAR(13)`** | `NOT NULL` | GLN-13 khách hàng nhận Pa-lét |
| `carton_qty` | `NUMERIC(12,3)` | `NOT NULL` | Số thùng `CS` trên Pa-lét |
| `net_weight_kg` | `NUMERIC(12,3)` | `NOT NULL` | Khối lượng tịnh (`KG`) |

### 4.6. `integration.int_retry_queue` — Hàng đợi thử lại tự động (`HTTP 503`)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `retry_id` | `BIGSERIAL` | **PK** | Khóa chính tự tăng |
| `event_id` | `VARCHAR(64)` | **FK** → `can_cte_events` | Sự kiện CTE chờ đồng bộ lại |
| `target_system` | `VARCHAR(30)` | `NOT NULL` | `VNPC`, `NATIONAL_TXNG`, `E_LABEL` |
| `idempotency_key` | `VARCHAR(128)` | `NOT NULL` | Giữ nguyên khóa Idempotency qua mọi lần retry |
| `payload_json` | `JSONB` | `NOT NULL` | Payload đã được lọc sạch trường nhạy cảm |
| `retry_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Số lần đã thử lại |
| `max_retries` | `INTEGER` | `NOT NULL DEFAULT 3` | Ngưỡng tối đa trước khi chuyển `DEAD_LETTER` |
| `next_retry_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm thử lại kế tiếp (exponential backoff) |
| `status` | `VARCHAR(20)` | `NOT NULL` | `PENDING`, `SUCCEEDED`, `DEAD_LETTER` |
| `last_error` | `TEXT` | `NULL` | Chi tiết lỗi HTTP gần nhất (`503 Service Unavailable`) |

### 4.7. `integration.int_audit_log` — Nhật ký kiểm toán giao dịch (Lưu ≥ 12 tháng sau HSD)
| Cột PostgreSQL | Kiểu dữ liệu | Khóa / Ràng buộc | Mô tả |
| :--- | :--- | :---: | :--- |
| `audit_id` | `BIGSERIAL` | **PK** | Khóa chính tự tăng (append-only) |
| `event_id` | `VARCHAR(64)` | `NULL` *(có thể là Recall Alert)* | Liên kết sự kiện CTE |
| `target_system` | `VARCHAR(30)` | `NOT NULL` | `VNPC`, `NATIONAL_TXNG`, `E_LABEL` |
| `idempotency_key` | `VARCHAR(128)` | `NOT NULL` | Khóa chống trùng lặp gửi đi |
| `http_status` | `INTEGER` | `NOT NULL` | `200`, `201`, `409`, `503`... |
| `sync_outcome` | `VARCHAR(20)` | `NOT NULL` | `SUCCESS`, `SKIPPED_409`, `RETRY_503`, `FAILED` |
| `returned_uid_link` | `VARCHAR(255)` | `NULL` | URL mã **UID GS1 Digital Link** trả về từ Cổng TXNG Quốc gia |
| `request_payload_sanitized` | `JSONB` | `NOT NULL` | Bản sao JSON đã lọc sạch dữ liệu thương mại nhạy cảm |
| `synced_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Thời điểm ghi vết |
| `retention_until_date` | `DATE` | `NOT NULL` | Mốc lưu trữ ≥ `HSD + 12 months` (Điều 52 NĐ 37) |
