# ĐỐI CHIẾU KỸ THUẬT SAP S/4HANA ODATA API (ZERO-COST ALIGNMENT)

**Mã tài liệu:** `DOC-P1-03`  
**Phiên bản:** 1.0 (Chốt theo Tổ hợp Thuận Mỹ `VN01` / `SL01` / `SL02` & chuẩn Ver 3)  
**Giai đoạn:** Phase 1 — Discovery & Business Analysis  
**Nguồn tham chiếu chuẩn:** SAP Business Accelerator Hub (`https://api.sap.com`) — SAP S/4HANA Cloud / On-Premise OData APIs

---

## 1. Tổng quan kiến trúc đồng bộ Clean Core (Side-by-Side Extensibility)

Theo chiến lược **Zero-Cost Professional Alignment** đã xác lập trong Project Charter, PoC không phụ thuộc vào môi trường SAP S/4HANA Cloud trả phí hoặc bản dùng thử 14 ngày bị giới hạn mở cổng API và xóa dữ liệu định kỳ. Thay vào đó, dự án thiết kế tầng **Source ERP Layer (PostgreSQL 16 Staging Tables)** tương thích **1:1** với đặc tả **SAP Standard OData V2/V4 APIs** trên SAP Business Accelerator Hub:

- **Nguyên lý Clean Core (Side-by-Side):** Giữ sạch hoàn toàn lõi SAP S/4HANA (không viết Z-code can thiệp vào bảng chuẩn `MARA`, `MCH1`, `MATDOC`). Mọi logic chuẩn hóa GS1 (`GTIN`, `GLN`, `SSCC`), kiểm soát chất lượng dữ liệu (**Data Quality Gates**), dựng phả hệ lô đa cấp (**Batch Genealogy**) và đẩy API sang hệ sinh thái TXNG Việt Nam đều chạy độc lập tại lớp **SAP-to-Vietnam Traceability Bridge**.
- **Giá trị chuyển giao sang dự án thực tế (WRICEF Interface FS):** Khi triển khai thực tế trên doanh nghiệp có **SAP BTP Integration Suite (Cloud Integration)**, đội kỹ thuật chỉ cần cấu hình *OData Adapter* đọc trực tiếp 3 API chuẩn dưới đây (cùng `API_BUSINESS_PARTNER` và `API_HANDLING_UNIT_SRV`) và giữ nguyên toàn bộ đặc tả **Field Mapping**, **DQ Rules**, **Canonical Model** và **CTE Event Mapping** của PoC.
- **Quy ước tổ chức áp dụng trong các ví dụ:**
  - Plant: `VN01` (Tổ hợp Chế biến Thanh long Long Châu — xã Thuận Mỹ, tỉnh Tây Ninh *(Long An cũ)*).
  - Storage Location: `SL01` (Cụm Tiếp nhận, Sơ chế & Kho mát Thuận Mỹ) và `SL02` (Khu Chế biến sâu & Kho thành phẩm HACCP Thuận Mỹ).

---

## 2. Bảng đối chiếu chi tiết 3 SAP Standard OData APIs & Tham chiếu mở rộng

### 2.1. `API_PRODUCT_SRV` — Material Master, Alternate UoM & GTIN/EAN

> **Vai trò:** Cung cấp thông tin danh mục nguyên liệu (`ROH`: thanh long tươi ruột đỏ/trắng) và thành phẩm/quy cách đóng gói (`FERT`: gói 250g, gói 500g mang `GTIN-13`; thùng 20 gói mang `GTIN-14`).  
> **Lưu ý kiến trúc:** `GTIN-13` và `GTIN-14` nằm hoàn toàn ở tầng Master Data này; `SSCC` **không** thuộc `API_PRODUCT_SRV`.

| OData Entity Set | Thuộc tính OData chuẩn (`api.sap.com`) | Bảng & Trường SAP chuẩn | Bảng Staging PoC (PostgreSQL) | Ánh xạ Canonical & Chuẩn GS1 / TCVN |
| :--- | :--- | :--- | :--- | :--- |
| `A_Product` | `Product` | `MARA-MATNR` | `stg_mara.matnr` | Mã vật tư nội bộ ERP (`Cấp 1`), khóa chính liên kết sang Cross-Ref |
| `A_Product` | `ProductType` | `MARA-MTART` | `stg_mara.mtart` | Phân loại `ROH` (NL tươi) / `FERT` (Thành phẩm sấy) |
| `A_Product` | `BaseUnit` | `MARA-MEINS` | `stg_mara.meins` | Đơn vị tính cơ sở (`KG` cho NL tươi; `PAC` cho gói thành phẩm) |
| `A_Product` | `IsBatchManagementRequired` | `MARA-XCHPF` | `stg_mara.xchpf` | Cờ bắt buộc quản lý lô (`true` cho 2 NL tươi & TP sấy; `false` cho phụ gia/túi bulk) |
| `A_Product` | `NetWeight` / `WeightUnit` | `MARA-NTGEW` / `MARA-GEWEI` | `stg_mara.ntgew` / `gewei` | Quy đổi khối lượng tịnh sang `KG` phục vụ kiểm toán **Mass Balance** |
| `A_ProductUnitsOfMeasure` | `AlternativeUnit` | `MARM-MEINH` | `stg_marm.meinh` | Đơn vị quy đổi đóng gói (`PAC` = Gói, `CS` = Thùng 20 gói) |
| `A_ProductUnitsOfMeasure` | `QuantityNumerator` / `QuantityDenominator` | `MARM-UMREZ` / `MARM-UMREN` | `stg_marm.umrez` / `umren` | Hệ số quy đổi (ví dụ: `1 CS = 20 PAC`, `1 PAC 250g = 0.25 KG`) |
| `A_ProductUnitsOfMeasureEAN` | `ProductStandardID` | `MEAN-EAN11` | `stg_mean.ean11` | Chuỗi **GTIN-13** (Gói 250g/500g) hoặc **GTIN-14** (Thùng 20 gói), lưu chuỗi chuẩn hóa 14 ký tự (left-pad `0` cho GTIN-13) và kiểm tra Mod-10 |
| `A_ProductUnitsOfMeasureEAN` | `InternationalArticleNumberCat` | `MEAN-EANTP` | `stg_mean.eantp` | Loại mã vạch GS1 (`HE` = EAN-13 / GTIN-13, `IC` = ITF-14 / GTIN-14) |
| `A_ProductUnitsOfMeasureEAN` | `ConsecutiveNumber` | `MEAN-LFNUM` | `stg_mean.lfnum` | Số thứ tự bản ghi EAN trên từng tổ hợp (`MATNR`, `MEINH`) |

---

### 2.2. `API_BATCH_SRV` — Batch Master & Batch Classification (Nông sản / QA)

> **Vai trò:** Quản lý định danh lô nguyên liệu (`Raw Batch`) và lô thành phẩm (`Finished Batch`), ngày sản xuất (NSX), hạn sử dụng (HSD) và đặc tính kiểm định nông sản/chế biến (`AUSP`).

| OData Entity Set | Thuộc tính OData chuẩn (`api.sap.com`) | Bảng & Trường SAP chuẩn | Bảng Staging PoC (PostgreSQL) | Ánh xạ Canonical & Chuẩn GS1 / TCVN |
| :--- | :--- | :--- | :--- | :--- |
| `Batch` | `Material` | `MCH1-MATNR` | `stg_mch1.matnr` | Khóa ngoại tham chiếu `stg_mara.matnr` |
| `Batch` | `BatchIdentifyingPlant` | `MCHA-WERKS` | `stg_mch1.werks` | Mã Plant (`VN01` — Tổ hợp Thuận Mỹ) |
| `Batch` | `Batch` | `MCH1-CHARG` | `stg_mch1.charg` | Mã lô nội bộ ↔ **GS1 AI (10)** (*Batch/Lot Number*, DQ Gate kiểm tra ≤ 20 ký tự, không ký tự đặc biệt) |
| `Batch` | `ManufactureDate` | `MCH1-HSDAT` | `stg_mch1.hsdat` | Ngày thu hoạch/sản xuất ↔ **GS1 AI (11)** (`YYMMDD`), thuộc nhóm **7 trường công khai** (Điều 23 NĐ 37) |
| `Batch` | `ShelfLifeExpirationDate` | `MCH1-VFDAT` | `stg_mch1.vfdat` | Hạn sử dụng (HSD) ↔ **GS1 AI (17)** (`YYMMDD`); dùng tính mốc lưu trữ Audit Log ≥ `HSD + 12 tháng` (Điều 52 NĐ 37) |
| `Batch` | `Supplier` | `MCH1-LIFNR` | `stg_mch1.lifnr` | Mã nhà cung cấp/nhà vườn (đối chiếu sang `GLN` nguồn gốc) |
| `Batch` | `BatchBySupplier` | `MCH1-LICHA` | `stg_mch1.licha` | Mã lô nhà vườn/phiếu cân thu hoạch (phục vụ truy ngược đến nông trại) |
| `BatchCharcValue` | `Characteristic` = `LOBM_UDCODE` / `Z_QA_STATUS` | `AUSP-ATNAM` / `ATWRT` | `stg_batch_qa.qa_status` | Trạng thái kiểm định QA (`PASSED` / `FAILED` / `PENDING`) + ngày kiểm định (`qa_date`, DQ Gate chặn nếu `qa_date < gr_date`) |
| `BatchCharcValue` | `Characteristic` = `Z_PUC_CODE` | `AUSP-ATWRT` | `stg_batch_qa.puc_code` | **Mã số vùng trồng (PUC)** theo quy định Bộ NN&PTNT (gắn trên Raw Batch tại `SL01`) |
| `BatchCharcValue` | `Characteristic` = `Z_CERT_STD` | `AUSP-ATWRT` | `stg_batch_qa.cert_std` | **Chứng nhận vùng trồng** (`VietGAP`, `GlobalGAP`) phục vụ truy xuất & nhãn điện tử |
| `BatchCharcValue` | `Characteristic` = `Z_MOISTURE_PCT` | `AUSP-ATFLV` | `stg_batch_qa.moisture_pct` | **Độ ẩm sau sấy lạnh (%)** — chỉ tiêu QA bắt buộc `< 15%` trên Finished Batch tại `SL02` |

---

### 2.3. `API_MATERIAL_DOCUMENT_SRV` — Goods Movement & Traceability Events

> **Vai trò:** Nguồn dữ liệu giao dịch cốt lõi (`MATDOC` trong SAP S/4HANA) để **Event Mapper** chuyển hóa chứng từ kế toán vật tư thành **5 loại sự kiện trọng yếu (CTE)** kèm đầy đủ **KDE** (*Who – What – Where – When – Why*).

| OData Entity Set | Thuộc tính OData chuẩn (`api.sap.com`) | Bảng & Trường SAP chuẩn | Bảng Staging PoC (PostgreSQL) | Ánh xạ Canonical & Sự kiện CTE |
| :--- | :--- | :--- | :--- | :--- |
| `A_MaterialDocumentHeader` | `MaterialDocument` | `MATDOC-MBLNR` | `stg_matdoc.mblnr` | Số chứng từ vật tư SAP (thành phần tạo khóa `Idempotency Key` chống gửi trùng) |
| `A_MaterialDocumentHeader` | `MaterialDocumentYear` | `MATDOC-MJAHR` | `stg_matdoc.mjahr` | Năm tài chính chứng từ |
| `A_MaterialDocumentHeader` | `PostingDate` | `MATDOC-BUDAT` | `stg_matdoc.budat` | Ngày hạch toán ↔ **KDE "When"** (`event_time`) |
| `A_MaterialDocumentHeader` | `DocumentDate` | `MATDOC-BLDAT` | `stg_matdoc.bldat` | Ngày chứng từ gốc |
| `A_MaterialDocumentItem` | `MaterialDocumentItem` | `MATDOC-ZEILE` | `stg_matdoc.zeile` | Dòng chi tiết chứng từ (`MBLNR + MJAHR + ZEILE` = khóa duy nhất 1 dòng biến động) |
| `A_MaterialDocumentItem` | `Material` | `MATDOC-MATNR` | `stg_matdoc.matnr` | Mã vật tư ↔ ánh xạ sang `GTIN-13/14` (**KDE "What"**) |
| `A_MaterialDocumentItem` | `Plant` | `MATDOC-WERKS` | `stg_matdoc.werks` | Mã nhà máy (`VN01`) ↔ `GLN` cấp Plant (**KDE "Where"**) |
| `A_MaterialDocumentItem` | `StorageLocation` | `MATDOC-LGORT` | `stg_matdoc.lgort` | Mã kho (`SL01` / `SL02`) ↔ `GLN` cấp Storage Location (**KDE "Where"**) |
| `A_MaterialDocumentItem` | `IssuingOrReceivingStorageLoc` | `MATDOC-UMLGO` | `stg_matdoc.umlgo` | Kho đích trong giao dịch chuyển kho `311` (`SL01` → `SL02`) |
| `A_MaterialDocumentItem` | `Batch` | `MATDOC-CHARG` | `stg_matdoc.charg` | Số lô phát sinh sự kiện ↔ **GS1 AI (10)** (**KDE "What"**) |
| `A_MaterialDocumentItem` | `GoodsMovementType` | `MATDOC-BWART` | `stg_matdoc.bwart` | Phân định loại CTE: `101` (GR PO → Receiving / GR Prod → Transformation Output), `311` (SL01→SL02 Transfer), `261` (GI Prod → Transformation Input), `551` (Scrapping → Process Scrap), `601` (GI Delivery → Shipping) |
| `A_MaterialDocumentItem` | `QuantityInEntryUnit` / `EntryUnit` | `MATDOC-ERFMG` / `ERFME` | `stg_matdoc.erfmg` / `erfme` | Số lượng & ĐVT giao dịch (DQ Gate chặn số lượng ≤ 0; quy đổi `KG` cho **Mass Balance**) |
| `A_MaterialDocumentItem` | `PurchaseOrder` | `MATDOC-EBELN` / `EKKO` | `stg_matdoc.ebeln` | Tham chiếu PO mua nguyên liệu (**KDE "Why"** cho CTE Receiving) |
| `A_MaterialDocumentItem` | `ManufacturingOrder` | `MATDOC-AUFNR` / `AFKO` | `stg_matdoc.aufnr` | **Khóa gom nhóm (Correlation Key)** ghép các dòng `261` (Input), `551` (Scrap) và `101` (Output) thành 1 **Transformation CTE** duy nhất |
| `A_MaterialDocumentItem` | `DeliveryDocument` | `MATDOC-VBELN_IM` / `LIKP` | `stg_matdoc.vbeln` | Tham chiếu Outbound Delivery (**KDE "Why"** cho CTE Shipping `601`) |
| `A_MaterialDocumentItem` | `Supplier` | `MATDOC-LIFNR` | `stg_matdoc.lifnr` | Mã NCC (**KDE "Who"** chiều nhận vào) |
| `A_MaterialDocumentItem` | `Customer` | `MATDOC-KUNNR` | `stg_matdoc.kunnr` | Mã Khách hàng/Nhà phân phối (**KDE "Who"** chiều xuất giao) |

---

### 2.4. Tham chiếu mở rộng: Business Partner, Plant/SLoc & Handling Unit (`GLN` / `SSCC`)

Để bao phủ trọn vẹn các thực thể định danh GS1 ngoài 3 API lõi trên, PoC đối chiếu thêm 3 nguồn chuẩn SAP:

| Thành phần nghiệp vụ | SAP Standard OData API / Bảng chuẩn | Thuộc tính / Trường khóa | Ánh xạ Staging PoC & GS1 |
| :--- | :--- | :--- | :--- |
| **Đối tác (Nhà cung cấp & Khách hàng)** | `API_BUSINESS_PARTNER` (`A_BusinessPartner`, `A_Supplier`, `A_Customer`) / `BUT000`, `LFA1`, `KNA1` | `BusinessPartner`, `Supplier` (`LIFNR`), `Customer` (`KUNNR`), `InternationalLocationNumber1/2` (`BBBNR`/`BBSNR`/`BUBKZ`) | Bảng `stg_bp` + Cross-Reference `xref_partner_gln` → **GLN-13** cho 3 Nhà cung cấp & 4 Khách hàng |
| **Nhà máy & Kho nội bộ** | `T001W` (Plant), `T001L` (Storage Location) | `WERKS` (`VN01`), `LGORT` (`SL01`, `SL02`) | Bảng `stg_locations` + Cross-Reference `xref_location_gln` → **GLN-13** riêng cho Plant `VN01`, Kho mát `SL01` và Khu chế biến/Kho TP `SL02` |
| **Đơn vị vận chuyển Pa-lét (Handling Unit)** | `API_HANDLING_UNIT_SRV` (`HandlingUnit`, `HandlingUnitItem`) / `VEKP`, `VEPO` | `HandlingUnitExternalID` (`VEKP-EXIDV`), `DeliveryDocument`, `Material`, `Batch`, `HandlingUnitQuantity` | Bảng `stg_handling_unit` → sinh mã **SSCC-18** (**GS1 AI 00**) động cho từng Pa-lét tại `SL02`, phục vụ CTE **Packing / Aggregation** và **Shipping (`601`)** |

---

## 3. Mẫu JSON Payload chuẩn SAP OData (Nghiệp vụ Thanh long sấy — Tổ hợp Thuận Mỹ)

*(Các mã GTIN-13 và GTIN-14 dưới đây đều sử dụng tiền tố Việt Nam `893` và đã kiểm chứng đúng chữ số kiểm tra Mod-10 theo chuẩn GS1).*

### 3.1. Mẫu 1 — `API_PRODUCT_SRV` (`A_ProductUnitsOfMeasureEAN`)
Gói thanh long sấy ruột đỏ 250g (`GTIN-13`: `8936012340013`) và quy cách Thùng 20 gói (`GTIN-14`: `18936012340010`):

```json
{
  "d": {
    "results": [
      {
        "Product": "FG-DF-RED-250G",
        "AlternativeUnit": "PAC",
        "ConsecutiveNumber": "1",
        "ProductStandardID": "8936012340013",
        "InternationalArticleNumberCat": "HE",
        "IsMainGlobalTradeItemNumber": true
      },
      {
        "Product": "FG-DF-RED-250G",
        "AlternativeUnit": "CS",
        "ConsecutiveNumber": "1",
        "ProductStandardID": "18936012340010",
        "InternationalArticleNumberCat": "IC",
        "IsMainGlobalTradeItemNumber": false
      }
    ]
  }
}
```

### 3.2. Mẫu 2 — `API_BATCH_SRV` (`Batch` kèm `to_BatchCharcValue`)
Một lô nguyên liệu thanh long ruột đỏ nhập vào Cụm sơ chế Thuận Mỹ (`VN01` / `SL01`), kèm Mã số vùng trồng (`Z_PUC_CODE`) và chứng nhận `GlobalGAP`:

```json
{
  "d": {
    "Material": "RM-DF-RED-FRESH",
    "BatchIdentifyingPlant": "VN01",
    "Batch": "RM20261101R01",
    "ManufactureDate": "/Date(1793491200000)/",
    "ShelfLifeExpirationDate": "/Date(1794700800000)/",
    "Supplier": "SUP-LA-001",
    "BatchBySupplier": "FARM-CT-TM-261101",
    "to_BatchCharcValue": {
      "results": [
        {
          "Characteristic": "Z_QA_STATUS",
          "CharcValue": "PASSED"
        },
        {
          "Characteristic": "Z_PUC_CODE",
          "CharcValue": "VN-LAOT-0045"
        },
        {
          "Characteristic": "Z_CERT_STD",
          "CharcValue": "GlobalGAP"
        },
        {
          "Characteristic": "Z_MOISTURE_PCT",
          "CharcValue": "84.5"
        }
      ]
    }
  }
}
```

> *(Ghi chú: Trên lô thành phẩm `FG-DF-RED-250G` sau sấy lạnh tại `SL02`, thuộc tính `Z_MOISTURE_PCT` mang giá trị đo thực tế `< 15.0`, ví dụ `"12.4"`).*

### 3.3. Mẫu 3 — `API_MATERIAL_DOCUMENT_SRV` (`A_MaterialDocumentItem`)
Giao dịch xuất tiêu hao nguyên liệu thanh long ruột đỏ (`GoodsMovementType: "261"`) tại khu chế biến `SL02` gắn với Lệnh sản xuất `PO-PRD-2026-0001`:

```json
{
  "d": {
    "MaterialDocument": "4900001024",
    "MaterialDocumentYear": "2026",
    "MaterialDocumentItem": "1",
    "Material": "RM-DF-RED-FRESH",
    "Plant": "VN01",
    "StorageLocation": "SL02",
    "Batch": "RM20261101R01",
    "GoodsMovementType": "261",
    "QuantityInEntryUnit": "500.000",
    "EntryUnit": "KG",
    "ManufacturingOrder": "10000451",
    "PostingDate": "/Date(1793664000000)/",
    "DocumentDate": "/Date(1793664000000)/"
  }
}
```

---

## 4. Danh mục màn hình SAP Fiori đối chiếu (Fiori UI Reference Checklist)

Khi có quyền truy cập SAP S/4HANA Practice System (ngắn hạn hoặc sandbox), cần chụp màn hình 4 ứng dụng Fiori chuẩn sau và lưu vào `docs/assets/` để đưa vào Phụ lục Functional Specification (FS), chứng minh tính tương thích **1:1** giữa PoC và hệ thống SAP thực tế:

| STT | Ứng dụng SAP Fiori / T-Code tương đương | App ID chuẩn | Các trường dữ liệu cần khoanh đỏ đối chiếu |
| :---: | :--- | :---: | :--- |
| **1** | **Manage Product Master Data** *(MM03)* | `F1602` | Tab *General Information* (`Product`, `Product Type`, `Base Unit`), Tab *Units of Measure* (`Alternative Unit`, hệ số `Numerator/Denominator`, `GTIN/EAN` & `EAN Category` cho `GTIN-13` / `GTIN-14`), cờ `Batch Management` |
| **2** | **Manage Batches** *(MSC3N)* | `F2462` | `Material`, `Batch` (`CHARG`), `Plant` (`VN01`), `Manufacture Date`, `Shelf Life Expiration Date (SLED)`, `Supplier` & `Supplier Batch`, và Tab *Classification* (`Z_PUC_CODE`, `Z_CERT_STD`, `Z_MOISTURE_PCT`, QA Status) |
| **3** | **Material Documents Overview** *(MIGO / MB51)* | `F1077` | `Material Document`, `Posting Date`, `Movement Type` (`101`, `311`, `261`, `551`, `601`), `Plant`/`Storage Location` (`SL01`/`SL02`), `Batch`, `Quantity`, và tham chiếu `Purchase Order` / `Production Order` / `Delivery` |
| **4** | **Batch Where-Used List** *(MB56 / CHVW)* | `MB56` | Cây quan hệ **Top-Down (Forward)** và **Bottom-Up (Backward)** giữa Raw Batch (`261`), Production Order (`AFKO`), Finished Batch (`101`) và Outbound Delivery (`601`) — dùng làm chuẩn đối chứng với kết quả truy vấn `WITH RECURSIVE` của PoC |
