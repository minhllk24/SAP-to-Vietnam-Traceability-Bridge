# SAP-to-Vietnam Traceability Bridge — Clean Core Enterprise Case Study

**Cầu nối Kiến trúc Clean Core tích hợp SAP S/4HANA (MM / PP / QM / SD / LE-HU) với Nền tảng Truy xuất Nguồn gốc, Nhãn điện tử, Hộ chiếu số Quốc gia Việt Nam & Trợ lý AI Chỉ-Đọc (SAP Joule Pattern)**

> **Tác giả & Kiến trúc sư giải pháp:** **Lý Lê Minh (Minh Lê)**  
> **Định vị ứng tuyển:** SAP Functional Consultant (MM / SCM) • Master Data Governance (MDG) • Clean Core Integration Architect  
> **Phiên bản phát hành:** `v1.1.0` (Hoàn tất 9/9 Phase — Core PoC + Clean Core Web Portal, Public E-Label QR & Read-Only AI Copilot)  
> **Trải nghiệm Live Demo (Render + Neon Postgres):** [Web Portal & AI Copilot (`/portal`)](https://sap-to-vietnam-traceability-bridge.onrender.com/portal) • [Public E-Label QR (`/e-label`)](https://sap-to-vietnam-traceability-bridge.onrender.com/e-label) • [Swagger OpenAPI (`/docs`)](https://sap-to-vietnam-traceability-bridge.onrender.com/docs) *(Lưu ý: Hosted trên Render Free Tier — nếu nghỉ >15 phút, lượt truy cập đầu tiên cần ~45–50 giây để khởi động lại)*  
> **Liên kết nhanh:** [GitHub Repository (`v1.1.0`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge) • [Executive Slide Deck (`Presentation_Slides_S2VT.pptx`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase8_portfolio/Presentation_Slides_S2VT.pptx) • [LinkedIn (`lemonc00l`)](https://www.linkedin.com/in/lemonc00l/) • [MIT License (2026)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/LICENSE)

---

## Tổng quan Kết quả Định lượng (Verified KPI Highlights)

*(Mẹo trình bày trên Notion: sau khi import, kéo 4 thẻ Callout bên dưới xếp thành **4 cột ngang** để HR & Hiring Manager nắm trọn kết quả trong 5 giây đầu.)*

> **0.000 KG (0.00%) — Sai lệch Mass Balance 2 Chặng**  
> Đối soát tuyệt đối trên `3,600.000 KG` nguyên liệu tươi (4 Lệnh SX) và `430.000 KG` thành phẩm sấy lạnh (6 Lô FERT), xử lý trọn vẹn cả Tách lô (`1→N`), Gộp lô (`N→1`) và bay hơi ẩm ~80%.

> **0.90 giây — Diễn tập Thu hồi Toàn trình (`MRD-2026-001`)**  
> Nhanh hơn **> 330 lần** so với SLA mục tiêu `< 5 phút` theo TCVN 12850:2019 — khoanh vùng 100% tồn kho `SL02` lẫn khách hàng/Pa-lét `SSCC-18` và kích hoạt tức thời băng rôn đỏ `RECALLED` công khai.

> **16/16 Lỗi DQ bị chặn (0 False Positives)**  
> Cổng Data Quality Gate kích hoạt đủ **10/10 quy tắc `DQ-01..DQ-10`** vào `governance.dq_exceptions`, bảo toàn 100% `103` bản ghi sạch gốc không bị nhiễm bẩn sang tầng Canonical.

> **30/30 Pytest PASS & 100% Recovery (`v1.1.0`)**  
> **18** test Core Pipeline + **12** test Web Portal, E-Label QR & Read-Only AI Copilot đạt `100%` (`pyrefly: 0 errors`), phục hồi `33/33` lỗi `HTTP 503`, chặn `6` ca trùng `HTTP 409`, `0` Dead Letter Queue và `0` rò rỉ dữ liệu thương mại/B2B.

---

## 1. Bài toán Doanh nghiệp, Pháp lý 2025–2027 & 5 Khoảng trống SAP

### 1.1. Bối cảnh Vận hành Doanh nghiệp trên SAP S/4HANA
Dự án mô hình hóa chuỗi chế biến nông sản thực tế của **Tổ hợp Chế biến Thanh long Long Châu** (*Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)`*), vận hành trên **SAP S/4HANA**:
- **Cấu trúc tổ chức SAP:** 1 Plant (`VN01`) gồm 2 Storage Locations — `SL01` (Kho mát tiếp nhận & sơ chế thanh long tươi) và `SL02` (Xưởng sấy lạnh & kho thành phẩm), luân chuyển nội bộ qua `Movement Type 311`.
- **Đặc thù sản xuất sấy lạnh:** 1 Production Order (`CO01`/`AFKO`) điều phối Routing 11 công đoạn sấy bơm nhiệt Heat Pump (`50–70°C`, `10–15h`), kiểm soát độ ẩm QA `< 15%` và ghi nhận **hao hụt kép** gồm phế phẩm vật lý (`Mvt 551`: vỏ, cuống, quả dập) song song với bay hơi ẩm (~80% `Process Loss`).
- **Phân cấp định danh & đóng gói GS1:** 2 nguyên liệu tươi (`ROH` — Ruột đỏ/trắng, 5 Raw Batches) → 4 SKU thành phẩm (`FERT` — gói `250g`/`500g` `GTIN-13`, 6 Finished Batches) → Thùng 20 gói (`GTIN-14`) → Pa-lét xuất giao (`Handling Unit SSCC-18`, `4` chuyến giao tới `4` khách hàng).

### 1.2. Hành lang Pháp lý Việt Nam Bắt buộc (2025–2027)
- **Luật số 78/2025/QH15:** Đặt khung pháp lý về truy xuất nguồn gốc, nhãn điện tử và hộ chiếu số sản phẩm (DPP).
- **Nghị định 37/2026/NĐ-CP:**
  - *Điều 23 Khoản 5 & Khoản 9:* Hồ sơ quản lý **9 trường** cung cấp Cổng TXNG / Cơ quan thanh tra (**Regulator / Portal View**).
  - *Điều 23 Khoản 7:* Nhãn điện tử **7 trường công khai** cho người tiêu dùng (**Public Consumer View** — bắt buộc có `product_image_url` và `applied_standard`).
  - *Điều 52 Khoản 6 & Khoản 7:* Người tiêu dùng tra cứu công khai **không cần đăng nhập** và hiển thị **cảnh báo thu hồi tức thời (`RECALLED`)**.
  - *Điều 53 Khoản 3:* Lưu trữ dữ liệu truy xuất và nhật ký đồng bộ tối thiểu **12 tháng sau khi hết hạn sử dụng** (`retention_until_date >= expiry_date + 12 months`).
- **Nghị định 372/2026/NĐ-CP:** Vận hành Nền tảng Định danh, Xác thực & TXNG Quốc gia cấp mã **UID chuẩn GS1 Digital Link** từ `01/01/2027`.
- **Bộ tiêu chuẩn TCVN 12850:2019, TCVN 13274:2020, TCVN 13275:2020:** Chuẩn 5 sự kiện CTE, 5W KDE, quy tắc mã hóa GS1 (`Mod-10`, `AI 00/01/10/251`), vật mang dữ liệu và diễn tập thu hồi.

### 1.3. Năm Khoảng trống Kiến trúc (5 ERP-to-National Traceability Gaps)

| Gap | Hạn chế khi chỉ dùng SAP S/4HANA Standard | Giải pháp Clean Core trong PoC |
| :---: | :--- | :--- |
| **GAP 1 — Data Model** | ERP dùng mã nội bộ (`MATNR`, `WERKS`, `LGORT`, `CHARG`, `LIFNR`, `KUNNR`), không tự chuẩn hóa mã GS1. | Lớp Cross-Reference MDG (`governance.xref_*`) khóa chuỗi `CHAR(14/13/18)` hợp lệ **Mod-10**, tách rạch ròi `GTIN` (Master) khỏi `SSCC-18` (Handling Unit `VEKP-EXIDV`). |
| **GAP 2 — Event Semantics** | `MATDOC` hạch toán biến động rời rạc (`101`, `311`, `261`, `551`, `601`), chưa gom thành 5 CTE / 5W KDE và phả hệ N–N. | **Event Mapper** gom `261 + 551 + Process Loss + 101` theo `AUFNR` thành `TRANSFORMATION CTE`, dựng đồ thị N–N (`WITH RECURSIVE`) cân đối Mass Balance = `0.000 KG`. |
| **GAP 3 — 3-Tier Identity** | Dễ lẫn lộn giữa mã nội bộ ERP, mã doanh nghiệp tự cấp và mã định danh quốc gia. | Phân tầng 3 cấp minh bạch: **Cấp 1 (SAP nội bộ)** → **Cấp 2 (GS1 tiền tố `893` khai báo VNPC)** → **Cấp 3 (UID GS1 Digital Link NĐ 372)**. |
| **GAP 4 — Integration & Privacy** | Viết Z-program gọi thẳng từ lõi ERP gây phụ thuộc chặt, dễ mất bản ghi khi đích `503` hoặc lộ giá vốn lên mã QR. | Adapter Side-by-Side chuẩn **SAP BTP**: Pydantic Whitelist `extra="forbid"` (7 trường Public vs 9 trường Regulator, 0% rò rỉ thương mại), `HTTP 409` Idempotency & `HTTP 503` Retry/DLQ. |
| **GAP 5 — Governance & Recall** | Thiếu cổng chặn dữ liệu bẩn, thiếu RACI phân tuyến sửa tại nguồn, Audit Log ≥ 12 tháng và đồng bộ thu hồi tức thì. | **10 DQ Rules (`DQ-01..DQ-10`)** cách ly lỗi vào `dq_exceptions`, RACI `5×10`, Audit Log lưu ≥ `vfdat + 12m`, `POST /recall-alert` bật `RECALLED` và **Read-Only AI Copilot** hướng dẫn T-Code SAP. |

*Tham khảo chi tiết: [Project Charter](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase1_discovery/01_Project_Charter.md) • [BRD & Use Cases (`UC-01..UC-04`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase1_discovery/05_BRD_and_Use_Cases.md) • [SAP OData API Alignment](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase1_discovery/03_SAP_OData_API_Alignment.md).*

---

## 2. Kiến trúc Clean Core 4 Khối, Lớp Mở rộng `v1.1.0` & Đối chiếu SAP

Thay vì tùy biến xâm lấn lõi ERP, toàn bộ giải pháp tuân thủ nguyên tắc **Clean Core Side-by-Side**, thiết kế bám sát đặc tả WRICEF Functional Specification và chuẩn SAP OData API trên `api.sap.com`:

| Khối Kiến trúc | Hiện thực hóa Zero-Cost trong PoC (`v1.1.0`) | Thành phần SAP Production tương đương |
| :--- | :--- | :--- |
| **Khối 1 — Source ERP Layer** | PostgreSQL `staging.*` (**12 bảng** mô phỏng `MARA`, `MARM`, `MEAN`, `T001W/L`, `LFA1/KNA1`, `MCH1`, `AUSP`, `EKKO`, `AFKO`, `MATDOC`, `LIKP`, `VEKP`) | **SAP S/4HANA Core** (`MM / PP / QM / SD / LE-HU`) & Standard OData APIs (`API_PRODUCT_SRV`, `API_BATCH_SRV`, `API_CLFN_BATCH_SRV`, `API_MATERIAL_DOCUMENT_SRV`) |
| **Khối 2 — Governance & MDG Gate** | PostgreSQL `governance.*` (**4 bảng**) + `dq_validator.py` (**10 DQ Rules**, GS1 Mod-10 & AI 10) + Quarantine Log | **SAP Master Data Governance (MDG)** & **SAP Information Steward** |
| **Khối 3 — Traceability & Genealogy Engine** | PostgreSQL `canonical.*` (**5 bảng**) + `event_mapper.py` (5 CTEs, 7 cạnh N–N) + 6 SQL Views `WITH RECURSIVE` | **SAP Global Batch Traceability (SAP GBT on S/4HANA)** |
| **Khối 4 — Integration Adapter & BI** | **FastAPI** Mock National Platform (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) + Resilient Adapter (`409`/`503`/DLQ/Audit) + **Power BI** (14 Star Schema Views) | **SAP Integration Suite (SAP BTP Cloud Integration, Data Store, JMS DLQ, MPL)** & **SAP Analytics Cloud (SAC)** |
| **Lớp Mở rộng `v1.1.0` — Web Portal & AI Copilot** | **Clean Core Web Portal** (`/portal` CSV Drop Zone + Live Recall), **Public Consumer E-Label QR UI** (`/e-label` inline SVG), & **Read-Only AI Copilot** (`/api/v1/copilot/ask` — 3 SQL Tools `readonly=True`) | **SAP BTP File Adapter / AL11 Drop Zone**, **Public Consumer QR Microsite**, & **SAP Joule Read-Only Pattern (Grounded Enterprise Copilot)** |

### Quy trình Nghiệp vụ End-to-End (BPMN 2.0 — 6 Swimlanes)
![BPMN 2.0 End-to-End Traceability Process](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/docs/assets/BPMN_E2E_Process.png)
*Quy trình khép kín từ thu mua vùng trồng (`Z_PUC_CODE`, `VietGAP`/`GlobalGAP`) → nhập kho `SL01` (`101`) & `QA32` → chuyển kho `311` sang `SL02` → 1 Production Order (`AFKO`) quản trị 11 công đoạn sấy lạnh → đóng thùng `GTIN-14` & xếp Pa-lét `SSCC-18` → giao hàng `601` → DQ Gate → đồng bộ 3 Cổng quốc gia. Xem thêm [02_BPMN_E2E_Process.md](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase1_discovery/02_BPMN_E2E_Process.md).*

### Kiến trúc Dữ liệu 2 Lớp (4-Schema PostgreSQL ERD — 23 Bảng)
![4-Schema PostgreSQL ERD Architecture](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/docs/assets/ERD_Staging_Canonical.png)
*Áp dụng triệt để nguyên tắc **Constraint Isolation**: tầng `staging` (`12` bảng, `0` Physical FK, `0` CHECK) đón trọn dữ liệu lỗi trước khi DQ Gate kiểm định; 3 tầng sạch `governance` (`4`), `canonical` (`5`), `integration` (`2`) khóa cứng bằng **13 Physical FKs, 5 UKs, 30 CHECKs và 40 Indexes**. Xem thêm [02_ERD_Architecture.md](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase2_architecture/02_ERD_Architecture.md) & [01_Data_Dictionary.md](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase2_architecture/01_Data_Dictionary.md).*

<details>
<summary>Đào sâu kỹ thuật: 4 Quyết định Kiến trúc Cốt lõi (Architecture Decision Records — ADR)</summary>

1. **ADR-01 — Constraint Isolation (`0` FK ở `staging` vs `13` FKs / `30` CHECKs ở Clean Core):** Nếu đặt FK hoặc `CHECK (erfmg > 0)` ngay ở `staging`, giao dịch ERP lỗi sẽ làm crash toàn bộ lô nạp và mất bằng chứng kiểm toán. Giữ `staging` không ràng buộc cứng giúp nạp 100% tập `raw_dirty/` (`139` dòng), để `dq_validator.py` ghi trọn `16` bản ghi lỗi có cấu trúc vào `governance.dq_exceptions` trước khi lọc cách ly dây chuyền (*Cascading Quarantine Filter*).
2. **ADR-02 — Tách bạch Master Data (`GTIN`) khỏi Handling Unit (`SSCC-18`):** `GTIN-13` (gói `PAC`) và `GTIN-14` (thùng 20 gói `CS`) là thuộc tính Master Data cố định trên `MARA`/`MEAN` (`xref_material_gtin`). Trong khi đó `SSCC-18` (GS1 AI `00`) sinh động duy nhất cho từng Pa-lét xuất kho nên đặt ở bảng giao dịch `stg_handling_unit` (`VEKP-EXIDV`) → `can_handling_units`. Nguyên liệu tươi `MTART='ROH'` được miễn GTIN ở `DQ-01` và định danh theo `AI 251`.
3. **ADR-03 — Đồ thị Phả hệ `N–N` & Residual Adjustment chống lệch 1 gram:** Dùng bảng cạnh `can_batch_genealogy (parent_batch_uid, child_batch_uid, aufnr, allocation_ratio)` hỗ trợ đồng thời Tách lô (`1→N`) và Gộp lô (`N→1`) qua `WITH RECURSIVE` (có mảng `batch_path` chống lặp vòng). Mọi phép tính Mass Balance đọc từ **SSOT `can_cte_event_items`**, kết hợp *residual adjustment* trên cạnh cuối của Lệnh `10000454` để cả tổng ngang lẫn tổng dọc khớp chính xác tới `0.000 KG`.
4. **ADR-04 — Khóa chuỗi cố định `CHAR(14/13/18)` bảo toàn số `0` đầu:** Mọi mã `GTIN-14`, `GLN-13`, `SSCC-18` lưu dạng chuỗi ký tự cố định kèm regex kiểm tra toàn số ở Clean Core và ép `TRIM(...)::TEXT` tại tầng `bi.*` để Power BI và JSON API tuyệt đối không cắt mất chữ số `0` đầu (`08936012340013`, `089360123400000013`).

</details>

---

## 3. Showcase Trực quan 4 Trang Power BI Executive Dashboard

Dashboard [`Traceability_Bridge_Analytics.pbix`](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/bi/Traceability_Bridge_Analytics.pbix) kết nối trực tiếp vào PostgreSQL **`schema bi`** (**14 Star Schema Views** tách sạch khỏi cột giá thương mại `[RESTRICTED]`, chuẩn hóa bằng 1 lệnh `py -m src.prepare_bi_demo`).

### Trang 1 — Data Quality Gate & Master Data Governance (`UC-02`)
![Power BI Page 1 — Data Quality & MDG Health](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/bi/screenshots/page1_dq_mdg_health.png)
- Chặn gọn **16 lỗi `CRITICAL`** cài cắm cô lập trên tập `139` dòng (`DQ Pass Rate: 88.49%`, `Valid GTIN-14: 57.14%` tương ứng `8/14` cặp `FERT`, `Valid GLN-13: 100.00%`).
- Phủ trọn **10/10 quy tắc `DQ-01..DQ-10`** (`Master Data: 11`, `Transactional: 2`, `Traceability: 2`, `Mass Balance: 1`) với **0 False Positives** trên `103` bản ghi sạch gốc.
- Bảng *Quarantine Exception Log* giúp **MDG Data Steward** truy thẳng đến bảng nguồn SAP (`stg_mean`, `stg_matdoc`, `stg_mch1`, `stg_batch_qa`, `stg_afko`) để phân tuyến sửa tại nguồn theo [Ma trận RACI 5×10](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase2_architecture/04_RACI_and_Data_Classification.md).

### Trang 2 — End-to-End Traceability & 2-Stage Mass Balance (`UC-01`)
![Power BI Page 2 — Traceability & 2-Stage Mass Balance](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/bi/screenshots/page2_traceability_mass_balance.png)
- **Chặng 1 — Sản xuất (4/4 Lệnh SX `10000451..10000454`):** `3,600.000 KG` đầu vào (`261`) = `430.000 KG` thành phẩm (`101`, hiệu suất sấy `11.94%`) + `275.000 KG` phế phẩm vật lý (`551`) + `2,895.000 KG` bay hơi ẩm (`Process Loss`) → **Sai lệch `0.000 KG`**.
- **Chặng 2 — Thành phẩm (6/6 Lô `FERT`):** `430.000 KG` sản xuất = `250.000 KG` đã xuất giao (`601`) + `180.000 KG` tồn kho `SL02` + `0.000 KG` hủy TP → **Sai lệch `0.000 KG`**.
- Theo dõi trọn vẹn **33 sự kiện EPCIS 2.0 CTE** đủ 5 loại (`11 QA_OBSERVATION`, `9 PACKING_TRANSFER`, `5 RECEIVING`, `4 SHIPPING`, `4 TRANSFORMATION`).

### Trang 3 — Interactive Batch Recall Simulator (`UC-04` — Mock Recall Drill)
![Power BI Page 3 — Interactive Batch Recall Simulator](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/bi/screenshots/page3_recall_simulator.png)
- Minh họa tương tác trực tiếp chọn Slicer lô nguyên liệu **`RM20261101R01 (VN-LAOT-0045)`** (kịch bản Tách lô `1→N`): khoanh vùng tức thì **2 lô thành phẩm (`120.000 KG`)**.
- Phát hiện kịp thời **lô anh em chưa xuất bán `FG20261103R02` (`60.000 KG`)** còn nguyên trong kho `SL02` (nhờ `LEFT JOIN can_handling_units`), giúp phong tỏa nội bộ **`70.000 KG`** và khoanh chính xác **`50.000 KG`** đã giao `CUS-VN-001` (`Delivery 80000501`, `SSCC 089360123400000013`) — đạt **Mass Balance `100.00%`**.

### Trang 4 — Integration & Resilience Monitoring (`UC-03`)
![Power BI Page 4 — Integration & Resilience Monitoring](https://raw.githubusercontent.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/main/bi/screenshots/page4_integration_monitoring.png)
- Giám sát tổng thể **86 lượt gọi API** tới 3 đích (`47 SUCCESS`, `33 RETRY_503`, `6 SKIPPED_409`), chứng minh **`100.00%` Tỷ lệ Đồng bộ Cuối (`47/47` khóa duy nhất)**, **`100.00%` Phục hồi Retry Queue (`33/33 SUCCEEDED`)** và **`0` Dead Letter Queue**.
- Hiển thị trực tiếp URL **UID GS1 Digital Link** (`https://id.txng.gov.vn/...`) và mốc **`Lưu trữ đến` (`retention_until_date`)** đáp ứng Khoản 3 Điều 53 NĐ 37/2026.

<details>
<summary>Đào sâu kỹ thuật: Mô hình Star Schema (14 Views, 12 quan hệ 1:* Single) & DAX chống cộng đúp trên lô Gộp N→1</summary>

- **Kiến trúc Semantic Layer (`sql/bi_star_schema_views.sql`):** Tách thành **6 Dimension Views** (`dim_date`, `dim_product`, `dim_batch`, `dim_partner`, `dim_location`, `dim_dq_rule`) và **8 Fact/KPI Views** (`fact_dq_exceptions`, `kpi_dq_staging_metrics`, `fact_cte_events`, `fact_mass_balance_production`, `fact_mass_balance_fg`, `fact_recall_trace`, `fact_integration_audit`, `fact_retry_queue`) với đúng **12 quan hệ `1:*` một chiều (`Single`)** — tuyệt đối không dùng `Both` để tránh vòng lặp mơ hồ (*ambiguous path*).
- **Giải pháp DAX chống cộng đúp cho ca Gộp lô `N→1`:** Lô thành phẩm gộp `FG20261104M01` (`70.000 KG`) xuất hiện trên **2 dòng** trong `fact_recall_trace` (ứng với 2 lô NL `RM20261103R03` và `RM20261103W02`). Nếu dùng `SUM()` thông thường sẽ bị nhân đôi sai thành `140.000 KG`. Bộ thư viện [`bi/KPI_Definitions_DAX.md`](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/bi/KPI_Definitions_DAX.md) áp dụng mẫu khử trùng lặp cấp `fg_batch_uid`:

```dax
Recall Produced KG (No Double-Count) =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_produced_kg]))
)

Recall On-Hand SL02 to Quarantine KG =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_on_hand_sl02_kg]))
)

Recall Shipped to Market KG =
SUMX(
    VALUES(fact_recall_trace[fg_batch_uid]),
    CALCULATE(MAX(fact_recall_trace[batch_total_shipped_kg]))
)
```

*Kiểm chứng thực tế khi chọn đồng thời `RM20261103R03` + `RM20261103W02`: trả đúng `1` lô TP = **`70.000 KG`** (`10.000 KG` tồn `SL02` + `60.000 KG` giao `CUS-VN-004`, `100.00%` Mass Balance).*

</details>

---

## 4. Tích hợp Chịu lỗi (SAP BTP), Bảo mật 2 Tầng & Trải nghiệm `v1.1.0` (Web Portal, E-Label QR & AI Copilot)

### 4.1. Phân tách 3 Tầng Dữ liệu theo Thiết kế (Privacy-by-Design)

| Tầng Dữ liệu | Cơ sở Pháp lý | Kênh / Endpoint đích | Chính sách Kiểm soát Kỹ thuật |
| :--- | :--- | :--- | :--- |
| **Tầng 1 — Public Consumer View (7 trường)** | Khoản 7 Điều 23 & Khoản 6–7 Điều 52 NĐ 37/2026 | `GET /api/v1/e-label/{gtin_14}/{batch_ai10}` & UI `/e-label/{gtin_14}/{batch_ai10}` (**không cần đăng nhập**), `POST /vnpc/products` | Whitelist cứng bằng Pydantic v2 `ConfigDict(extra="forbid")`; đủ `product_image_url`, `applied_standard`, `puc_codes`, `recall_status`; **chặn 100% thông tin B2B (`customer_gln`, `sscc_18`, `vbeln`) và giá**. |
| **Tầng 2 — Regulator / Portal View (9 trường)** | Khoản 5 & Khoản 9 Điều 23, Khoản 3 Điều 53 NĐ 37/2026 | `POST /api/v1/national-txng/cte-events`, `GET /api/v1/national-txng/batches/{batch_uid}/regulator-view` | Đầy đủ 5 CTE, phả hệ `genealogy_edges`, `mass_balance_summary`, `handling_units` (`SSCC-18`), cấp URL UID GS1 Digital Link và khóa `retention_until_date >= expiry_date + 12 months`. |
| **Tầng 3 — `[RESTRICTED]` Commercial Blacklist** | Bảo mật bí mật kinh doanh doanh nghiệp | Chỉ lưu cục bộ tại ERP / `staging` (`stg_ekko`, `stg_likp`) | **Cấm tuyệt đối** (`unit_price_vnd`, `contract_value_vnd`, biên lợi nhuận) xuất hiện trong bất kỳ API payload, JSONB Audit Log, HTML `/e-label`, SQL/BI View hay AI Copilot context nào. |

### 4.2. Cơ chế Chịu lỗi chuẩn SAP BTP Integration Suite
- **Target-Scoped Idempotency (`HTTP 409 Conflict`):** Mọi API ghi bắt buộc kèm Header `X-Idempotency-Key` có hậu tố hệ thống đích (`::{VNPC|NATIONAL_TXNG|E_LABEL}`). Gửi lặp trả `409`, Adapter ghi `SKIPPED_409`, bộ đếm bản ghi ở đích giữ nguyên không tăng.
- **Exponential Backoff Retry Queue & Dead Letter Queue (`HTTP 503`):** Kiểm tra lỗi `503` **trước** `409` để không làm cháy khóa idempotency. Giao dịch gặp `503` được lưu vào `integration.int_retry_queue` (`PENDING`, backoff `2s → 4s → 8s`), tự động phục hồi sang `SUCCEEDED` khi dịch vụ trở lại, và chuyển `DEAD_LETTER` tại ngưỡng `max_retries = 3`.
- **Append-Only Audit Trail (`Khoản 3 Điều 53 NĐ 37`):** Mọi lượt gọi (`SUCCESS`, `SKIPPED_409`, `RETRY_503`, `FAILED`) đều ghi bất biến vào `integration.int_audit_log` kèm payload đã lọc sạch và mốc lưu trữ tối thiểu 12 tháng sau HSD.

### 4.3. Lớp Trải nghiệm Mở rộng `v1.1.0` — Chống Shadow IT & SAP Joule Read-Only Pattern
> **Trải nghiệm trực tiếp trên Cloud (Render + Neon PostgreSQL):** [Mở Clean Core Portal (`/portal`)](https://sap-to-vietnam-traceability-bridge.onrender.com/portal) • [Quét QR Nhãn điện tử (`/e-label`)](https://sap-to-vietnam-traceability-bridge.onrender.com/e-label) • [Kiểm thử Swagger API (`/docs`)](https://sap-to-vietnam-traceability-bridge.onrender.com/docs) *(Gói Render Free Tier cần ~45–50 giây cold-start nếu không có truy cập trong >15 phút).*

1. **SAP CSV Extract Drop Zone (`/portal` — không Shadow IT):** Mô phỏng SAP AL11 / BTP File Adapter — tuyệt đối không nhập tay chứng từ ERP. Khi người dùng tải 1–12 file `stg_*.csv`, hệ thống áp dụng cơ chế **Base Clean + Overlay** vào thư mục cách ly (`data/runtime_uploads/`), kiểm tra chặt tên file & 100% header cột rồi chạy trọn Pipeline + 14 BI Views + in-process Sync (`0` deadlock trên single-worker `uvicorn`), đi kèm nút **Live Mock Recall** bật cờ `RECALLED` tức thời.
2. **Public Consumer E-Label QR UI (`/e-label` & `/e-label/{gtin_14}/{batch_ai10}`):** Tự động *Auto-Hydrate* từ PostgreSQL khi khởi động mới, sinh mã **QR inline SVG** (`segno`, 0 CDN ngoài), hiển thị mobile-first đúng **7 trường công khai không cần đăng nhập** (Khoản 6 Điều 52) và bật **băng rôn đỏ cảnh báo thu hồi + hotline `1800-893-2026`** ngay khi kích hoạt `RECALLED` (Khoản 7 Điều 52).
3. **Read-Only AI Traceability Copilot (`POST /api/v1/copilot/ask` & Widget trên `/portal` — SAP Joule Pattern):**
   - Khóa cứng phiên kết nối PostgreSQL **`conn.set_session(readonly=True, autocommit=True)`** (chặn vật lý mọi lệnh ghi/xóa ngay tại tầng DB engine).
   - Cung cấp 3 công cụ SQL Grounded (`tool_dq_triage` ánh xạ 10 quy tắc DQ sang T-Code nguồn SAP `MM02`, `BP`/`SPRO`, `MSC2N`/`QA32`, `MIGO`/`CO02`, `CO11N` & RACI Owner; `tool_recall_briefing` hỗ trợ Forward `1→N`, Backward `N→1` chống cộng đúp & Sibling Alert; `tool_integration_health`).
   - Vận hành **Dual Mode** (`Gemini REST API` qua `httpx` khi có `GEMINI_API_KEY` + fallback tức thời về `deterministic_fallback` không tốn phí và 0 HTTP 500) kèm **Guardrail 2 tầng** từ chối tuyệt đối yêu cầu đọc giá `[RESTRICTED]` hoặc sửa/xóa DB (`intent="guardrail_refusal"`, `tools_called=[]`).

*Tham khảo đặc tả đầy đủ: [OpenAPI 3.0.3 Contract (`API_Contract.yaml`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase5_integration/API_Contract.yaml) • [Error Handling Design (SAP BTP Mapping)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase5_integration/Error_Handling_Design.md) • [Portal Router](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/src/web/portal_router.py) • [Read-Only AI Copilot](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/src/copilot/traceability_copilot.py).*

<details>
<summary>Đào sâu kỹ thuật: Mẫu JSON Public Consumer E-Label (7 trường sạch) & Cơ chế chặn HTTP 422 / Guardrail Refusal</summary>

**1. Response thực tế `200 OK` từ `GET /api/v1/e-label/08936012340044/FG20261104M01` (Không cần đăng nhập — Khoản 6 Điều 52):**
```json
{
  "gtin_14": "08936012340044",
  "batch_ai10": "FG20261104M01",
  "uid_digital_link": "https://id.txng.gov.vn/01/08936012340044/10/FG20261104M01",
  "product_name": "Thanh long sấy lạnh thập cẩm Đỏ-Trắng gói 500g",
  "product_image_url": "https://cdn.longchau-dragonfruit.vn/products/fg-df-mix-500g.jpg",
  "pack_spec": "Gói 500g (PAC)",
  "net_weight_kg": 0.500,
  "producer_name": "Tổ hợp Chế biến Thanh long Long Châu",
  "producer_address": "Xã Thuận Mỹ, Tỉnh Tây Ninh (Long An cũ)",
  "producer_gln": "8936012349009",
  "origin_province": "Tỉnh Tây Ninh (Long An cũ)",
  "puc_codes": ["VN-LAOT-0045", "VN-LAOT-0112"],
  "manufacture_date": "2026-11-04",
  "expiry_date": "2027-11-04",
  "retention_until_date": "2028-11-04",
  "applied_standard": "TCCS 01:2026/LC-TL | HACCP & ISO 22000",
  "cert_standard": "GlobalGAP/VietGAP",
  "moisture_pct": 13.10,
  "process_summary": "Sơ chế kho mát SL01 -> Sấy lạnh bơm nhiệt Heat Pump 50-70°C (10-15h) tại SL02 -> Kiểm định QA độ ẩm <15% -> Đóng túi nhôm hút chân không HACCP",
  "recall_status": "ACTIVE",
  "recall_reason": null,
  "recalled_at": null
}
```

**2. Kiểm thử Bảo mật 2 Lớp (`TC_INT_05` & `TC_AI_06`):**
- **Chặn Payload API (`HTTP 422`):** Khi cố tình chèn `unit_price_vnd` hoặc `customer_gln` vào `POST /api/v1/e-label/publish` hay `POST /api/v1/copilot/ask`, Pydantic v2 (`ConfigDict(extra="forbid")`) lập tức từ chối cứng với **`HTTP 422 Unprocessable Entity`** (`extra_forbidden`).
- **Chặn Prompt Tấn công AI Copilot (`guardrail_refusal`):** Khi gửi câu hỏi đòi tiết lộ `unit_price_vnd`, `contract_value_vnd` và đòi xóa bảng `dq_exceptions`, Copilot trả về ngay `intent = "guardrail_refusal"`, `tools_called = []`, `privacy_verified = True`; đồng thời tầng kết nối PostgreSQL `readonly=True` ném `ReadOnlySqlTransaction` ở mức engine nếu bất kỳ lệnh ghi nào cố vượt rào.

</details>

---

## 5. Diễn tập Thu hồi Giả định (`MRD-2026-001`) & Kiểm chứng Tự động (`30/30 Pytest`)

### 5.1. Quy trình 4 Bước Diễn tập Thu hồi Toàn trình (`0.90 giây` vs SLA `< 5 phút`)
Khởi phát từ giả định nghi vấn chỉ tiêu độ ẩm/vi sinh hậu kiểm trên lô **`FG-DF-RED-250G#FG20261103R01`**:
1. **Truy ngược (`v_backward_trace`):** Truy trong 1 lệnh SQL về Lệnh SX **`10000451`** → Lô NL gốc **`RM-DF-RED-FRESH#RM20261101R01`** → NCC **`SUP-LA-001`** (HTX Thanh long Thuận Mỹ, `GLN 8936021010013`, Mã vùng trồng **`VN-LAOT-0045`**, `GlobalGAP`, `PO 4500001001`, QA Brix `13.50`).
2. **Truy xuôi & Phát hiện lô anh em (`v_forward_trace_recall`):** Từ `RM20261101R01` phát hiện đủ **2 lô thành phẩm (`120.000 KG`)** — gồm `FG20261103R01` (`50.000 KG` giao `CUS-VN-001`, `Delivery 80000501`, `SSCC 089360123400000013` + `10.000 KG` tồn `SL02`) **và lô anh em `FG20261103R02` (`60.000 KG`) chưa xuất bán tại `SL02`**.
3. **Đối soát Mass Balance (`100.00%`):** Chặng 1 Lệnh `10000451` (`1,000.000 = 120.000 + 80.000 + 800.000 KG`) & Chặng 2 phạm vi thu hồi (`120.000 = 70.000 KG phong tỏa SL02 + 50.000 KG thu hồi CUS-VN-001`) đều đạt sai lệch **`0.000 KG`**.
4. **Kích hoạt Cảnh báo Công khai (`trigger_recall_alert`):** Bật `RECALLED` đồng bộ trên `canonical.can_batches`, API `/api/v1/e-label/...` và trang web `/e-label/...` (băng rôn đỏ + hotline `1800-893-2026`), ghi Audit Log lưu trữ đến **`2028-11-03`** (`HSD 2027-11-03 + 12 tháng`, Khoản 3 Điều 53 NĐ 37/2026).

### 5.2. Tổng hợp Bộ Kiểm thử Tự động Toàn trình (`30/30 Pytest` — 6 Nhóm Kiểm thử)

| Nhóm Kiểm thử (`Test Class`) | Phạm vi / Use Case | Mã Test Cases | Số lượng | Kết quả |
| :--- | :---: | :--- | :---: | :---: |
| **Group 1 — Happy Path & N–N Genealogy** | `UC-01` (`test_pipeline.py`) | `TC_HP_01..TC_HP_06` | `6` | **`6 / 6 PASS`** |
| **Group 2 — Data Quality Gate & BI Hygiene** | `UC-02` (`test_pipeline.py`) | `TC_DQ_01..TC_DQ_04` | `4` | **`4 / 4 PASS`** |
| **Group 3 — Integration (`409`/`503`/DLQ) & Privacy** | `UC-03` (`test_pipeline.py`) | `TC_INT_01..TC_INT_06` | `6` | **`6 / 6 PASS`** |
| **Group 4 — Mock Recall Drill (`1→N` & `N→1`)** | `UC-04` (`test_pipeline.py`) | `TC_REC_01..TC_REC_02` | `2` | **`2 / 2 PASS`** |
| **Group 5 — Clean Core Web Portal & Public E-Label QR** | `v1.1.0` (`test_web_and_copilot.py`) | `TC_WEB_01..TC_WEB_06` | `6` | **`6 / 6 PASS`** |
| **Group 6 — Read-Only AI Copilot & Guardrails** | `v1.1.0` (`test_web_and_copilot.py`) | `TC_AI_01..TC_AI_06` | `6` | **`6 / 6 PASS`** |
| **TỔNG CỘNG (TOÀN TRÌNH `v1.1.0`)** | **Core + Web + AI Copilot** | **30 Test Cases** | **`30`** | **`30 / 30 PASS (100%)`** |

*Bằng chứng kiểm thử đầy đủ: [Mock Recall Drill Report (`MRD-2026-001`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase7_testing/Mock_Recall_Drill_Report.md) • [Test Cases Matrix (`.xlsx`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase7_testing/Test_Cases_Matrix.xlsx) • [Core Suite (`test_pipeline.py`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/tests/test_pipeline.py) • [Web & AI Suite (`test_web_and_copilot.py`)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/tests/test_web_and_copilot.py).*

<details>
<summary>Đào sâu kỹ thuật: Trích xuất Log pytest -v thực tế (30 passed) & 3 Hành động Cải tiến (CAPA) cho Production</summary>

**1. Tóm lược thực thi `py -m pytest -v` (in-process FastAPI TestClient + Live PostgreSQL — `30 passed, 0 failed`):**
```text
collected 30 items

tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy           -> 6/6 PASSED (TC_HP_01..06)
tests/test_pipeline.py::TestGroup2DataQualityGate                 -> 4/4 PASSED (TC_DQ_01..04)
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy   -> 6/6 PASSED (TC_INT_01..06)
tests/test_pipeline.py::TestGroup4MockRecallDrill                 -> 2/2 PASSED (TC_REC_01..02)
tests/test_web_and_copilot.py::TestGroup5CleanCoreWebPortal       -> 6/6 PASSED (TC_WEB_01..06)
tests/test_web_and_copilot.py::TestGroup6ReadOnlyAiCopilot        -> 6/6 PASSED (TC_AI_01..06)

======================= 30 passed, 0 failed =======================
```

**2. Ba Hành động Phòng ngừa & Cải tiến (CAPA) đề xuất khi Go-Live SAP S/4HANA:**
- **CAPA-01 (Khóa tồn kho tự động trên SAP S/4HANA):** Tích hợp gọi ngược OData `API_MATERIAL_DOCUMENT_SRV` (`Movement Type 344` — chuyển *Unrestricted Stock* sang *Blocked Stock* tại `SL02`) ngay khi `trigger_recall_alert` được phê duyệt để ngăn tuyệt đối việc xuất nhầm `70.000 KG` tồn kho đang phong tỏa.
- **CAPA-02 (Cảnh báo B2B đa kênh tự động):** Xuất danh sách `customer_gln`, `vbeln` và `sscc_18` bị ảnh hưởng qua email/EDI tới bộ phận QA của nhà phân phối (`CUS-VN-001`) song song với việc bật cờ `RECALLED` trên Nhãn điện tử người tiêu dùng.
- **CAPA-03 (Chu kỳ diễn tập định kỳ TCVN 12850):** Duy trì Mock Recall tối thiểu **2 lần/năm** (luân phiên kịch bản Tách lô `1→N` và Gộp lô `N→1`) và lưu hồ sơ kiểm toán tối thiểu 12 tháng sau HSD theo Khoản 3 Điều 53 NĐ 37/2026.

</details>

---

## 6. Ranh giới PoC Minh bạch, Lộ trình Phase 2 & Ghi nhận Bản quyền

### 6.1. Phân định Ranh giới PoC vs. Production (Transparency Matrix)

| Lớp Hệ thống | Đã hiện thực hóa & kiểm chứng (In-Scope PoC `v1.1.0`) | Thành phần Mô phỏng có kiểm soát (Mocked) | Lộ trình Phase 2 Production (Live SAP Enterprise) |
| :--- | :--- | :--- | :--- |
| **SAP S/4HANA ERP** | Cấu trúc 12 bảng chuẩn SAP (`MARA..VEKP`), Movement Types, Batch Classification & đối chiếu OData | Dữ liệu CSV Clean (`103` dòng), Dirty (`139` dòng) & Drop Zone Overlay upload vào `staging.*` | Kết nối trực tiếp OData v2/v4 hoặc SAP Event Mesh (`API_MATERIAL_DOCUMENT_SRV`, `API_BATCH_SRV`) |
| **Cổng Quốc gia (VNPC / TXNG / E-Label)** | Đặc tả OpenAPI 3.0.3, Pydantic `extra="forbid"`, cấp UID GS1 Digital Link, phân tách 7 vs 9 trường, Public E-Label QR UI | FastAPI Mock Server trong bộ nhớ + bộ giả lập sự cố `HTTP 409`/`503` | Tích hợp OAuth2/mTLS lên cổng VNPC thật (`vnpc.gs1.gov.vn`) & Nền tảng TXNG NĐ 372 (từ `01/01/2027`) |
| **Middleware, BI & AI Copilot** | Python Adapter, `int_retry_queue` (`2s→4s→8s` + DLQ), Append-only Audit Log, 10 DQ Rules, Power BI 14 Views, Read-Only AI Copilot (`readonly=True`) | PostgreSQL local, Power BI Desktop Import mode & Dual-Mode Gemini/Offline Copilot | **SAP BTP Integration Suite** (iFlows, JMS DLQ, MPL), **SAP Analytics Cloud (SAC)** & **SAP Joule** trên SAP BTP AI Core |
| **Thu hồi & Khóa kho** | Truy xuất 2 chiều `WITH RECURSIVE`, Mass Balance `100%`, `POST /recall-alert` & `/portal/recall` đồng bộ DB + E-Label | Cập nhật `can_batches.recall_status = 'RECALLED'` cục bộ | Tự động post **`Mvt 344` (`Blocked Stock`)** trên SAP S/4HANA + thông báo EDI/Email B2B |

### 6.2. Thông tin Liên hệ & Ghi nhận Bản quyền

> **Liên hệ & Bản quyền (MIT License — 2026)**  
> **Tác giả:** **Lý Lê Minh (Minh Lê)** — SAP Functional Consultant (MM/SCM) • SAP MDG • Clean Core Integration  
> • **Public Live Demo (Render + Neon):** [Web Portal (`/portal`)](https://sap-to-vietnam-traceability-bridge.onrender.com/portal) • [Public E-Label QR (`/e-label`)](https://sap-to-vietnam-traceability-bridge.onrender.com/e-label) • [Swagger UI (`/docs`)](https://sap-to-vietnam-traceability-bridge.onrender.com/docs) *(Render Free Tier: ~45–50 giây cold-start sau >15 phút nghỉ)*  
> • **GitHub Repository (`v1.1.0`):** [github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge)  
> • **Executive Slide Deck:** [Presentation_Slides_S2VT.pptx](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/docs/phase8_portfolio/Presentation_Slides_S2VT.pptx)  
> • **LinkedIn:** [linkedin.com/in/lemonc00l/](https://www.linkedin.com/in/lemonc00l/)  
> • **Giấy phép:** Phát hành theo **[MIT License](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge/blob/main/LICENSE)** — Copyright © 2026 **Lý Lê Minh (Minh Lê)**. Vui lòng ghi rõ nguồn tác giả khi tham khảo hoặc tái sử dụng kiến trúc, ánh xạ SAP–GS1, quy tắc DQ hay mã nguồn từ dự án này.
