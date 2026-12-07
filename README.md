<div align="center">

# SAP-to-Vietnam Traceability Bridge

**An Enterprise Proof of Concept (PoC) for SAP S/4HANA Integration, Master Data Governance (MDG), and National Supply Chain Traceability**

[![SAP Clean Core](https://img.shields.io/badge/SAP%20S%2F4HANA-Clean%20Core%20PoC-0FAAFF?style=for-the-badge&logo=sap&logoColor=white)](docs/phase1_discovery/03_SAP_OData_API_Alignment.md)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16%20(4%20Schemas)-336791?style=for-the-badge&logo=postgresql&logoColor=white)](docs/phase2_architecture/02_ERD_Architecture.md)
[![Python & FastAPI](https://img.shields.io/badge/Python%20%7C%20FastAPI-Integration%20Adapter-009688?style=for-the-badge&logo=fastapi&logoColor=white)](docs/phase1_discovery/05_BRD_and_Use_Cases.md)
[![GS1 Digital Link](https://img.shields.io/badge/GS1-GTIN%20%7C%20GLN%20%7C%20SSCC%20%7C%20UID-F26522?style=for-the-badge)](docs/phase2_architecture/SAP_to_GS1_Mapping.xlsx)
[![Vietnam Compliance](https://img.shields.io/badge/Vietnam%20Law-78%2F2025%20%E2%80%A2%20N%C4%90%2037%20%26%20372-B91C1C?style=for-the-badge)](docs/phase1_discovery/04_CTE_KDE_Matrix.md)
[![Power BI](https://img.shields.io/badge/Power%20BI-4--Page%20Analytics-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)](#4-kiến-trúc-giải-pháp-4-khối-chức-năng)

**Định vị Portfolio:** SAP Functional Consultant (MM / PP / QM / SD) • Master Data Governance (MDG) • Enterprise Integration Architect

[Project Charter](docs/phase1_discovery/01_Project_Charter.md) • [BPMN 2.0 Process](docs/phase1_discovery/02_BPMN_E2E_Process.md) • [SAP OData Alignment](docs/phase1_discovery/03_SAP_OData_API_Alignment.md) • [Data Dictionary](docs/phase2_architecture/01_Data_Dictionary.md) • [4-Schema ERD](docs/phase2_architecture/02_ERD_Architecture.md) • [DQ Rules](docs/phase2_architecture/03_DQ_Rules_Catalog.md)

</div>

---

## 1. Bối cảnh nghiệp vụ & Bài toán giải quyết

Các doanh nghiệp sản xuất – chế biến nông sản tại Việt Nam vận hành trên **SAP S/4HANA ERP** có nền tảng hạch toán vật tư và quản trị lô (`Material Master`, `Batch Management`, `Production Order`, `MATDOC`) rất chặt chẽ. Tuy nhiên, ERP nội bộ **không tự động đáp ứng** hành lang pháp lý mới về định danh, truy xuất nguồn gốc (TXNG), nhãn điện tử và hộ chiếu số sản phẩm theo **Luật số 78/2025/QH15**, **Nghị định 37/2026/NĐ-CP** (Điều 23, 52, 53), **Nghị định 372/2026/NĐ-CP** và bộ tiêu chuẩn **TCVN 12850 / 13274 / 13275**.

Dự án mô phỏng chuỗi vận hành khép kín của **Tổ hợp Chế biến Thanh long Long Châu (xã Thuận Mỹ, tỉnh Tây Ninh (Long An cũ) — Plant `VN01`, Storage Locations `SL01` & `SL02`)**, giải quyết trọn vẹn **5 Khoảng trống Kiến trúc (ERP-to-National Traceability Gaps)**:

| Gap | Bản chất khoảng trống | Giải pháp trong PoC |
| :---: | :--- | :--- |
| **GAP 1 — Data Model** | SAP dùng mã nội bộ (`MATNR`, `WERKS`, `LGORT`, `CHARG`, `LIFNR`, `KUNNR`); Cổng QG yêu cầu chuẩn GS1 (`GTIN-13/14`, `GLN-13`, `SSCC-18`). | Cross-Reference MDG (`xref_*`) lưu chuỗi cố định `CHAR(14)` / `CHAR(13)` / `CHAR(18)` hợp lệ **Mod-10**, tách biệt `GTIN` (Master) vs `SSCC` (Handling Unit `VEKP-EXIDV`). |
| **GAP 2 — Event Semantics** | SAP ghi nhận biến động kế toán rời rạc (`Mvt 101, 261, 311, 551, 601`); TXNG yêu cầu **5 sự kiện CTE** kèm **5 chiều KDE** (*Who–What–Where–When–Why*). | **Event Mapper** gom nhóm `261 + 551 + Process Loss + 101` theo `AUFNR` thành `TRANSFORMATION` CTE và dựng đồ thị phả hệ **N–N** (`WITH RECURSIVE`). |
| **GAP 3 — Identity & Trust** | Thiếu phân tầng giữa mã nội bộ ERP, mã doanh nghiệp tự cấp và mã định danh quốc gia. | Phân tầng 3 cấp rõ ràng: **Cấp 1 (SAP)** → **Cấp 2 (GS1 tiền tố `893` khai báo VNPC)** → **Cấp 3 (UID GS1 Digital Link từ 01/01/2027)**. |
| **GAP 4 — Integration & Privacy** | Kết nối điểm–điểm gây phụ thuộc chặt và nguy cơ rò rỉ dữ liệu thương mại nhạy cảm. | Kiến trúc **Clean Core Side-by-Side**: tách bạch **7 trường Public** (Whitelist Pydantic `extra="forbid"`), **9 trường Internal/Regulated** và chặn tuyệt đối **Blacklist** (`unit_price_vnd`, `contract_value_vnd`). |
| **GAP 5 — Governance & Recall** | Thiếu cổng chặn dữ liệu rác, RACI, Audit Log ≥ 12 tháng sau HSD & cơ chế thu hồi đồng bộ. | **10 DQ Rules + 2 Integration Failover Gates** (`dq_exceptions`, `HTTP 409/503` Retry Queue), Ma trận RACI, cân đối **Mass Balance = 0%**, và `POST /recall-alert` lên Nhãn điện tử. |

---

## 2. Trực quan hóa Quy trình & Kiến trúc Dữ liệu

### 2.1. Quy trình End-to-End Chế biến Thanh long sấy (BPMN 2.0 — 6 Swimlanes)
> Bao phủ toàn bộ vòng đời từ vùng trồng đạt chuẩn VietGAP/GlobalGAP (`Z_PUC_CODE`) → Nhập kho `SL01` (`101`) → Kiểm định QA (`QA32`) → Chuyển kho `SL01 → SL02` (`311`) → **1 Production Order (`CO01`/`AFKO`) cho Routing 11 công đoạn sấy lạnh** (`261` + `551` + bay hơi ẩm + `101`, hỗ trợ Tách lô & Gộp lô) → Đóng thùng `GTIN-14` & Pa-lét `SSCC-18` → Giao hàng `601` → **DQ Gate & Integration Adapter** → VNPC / Cổng TXNG / Nhãn điện tử NĐ 372.

<p align="center">
  <a href="docs/assets/BPMN_E2E_Process.png">
    <img src="docs/assets/BPMN_E2E_Process.png" alt="BPMN 2.0 End-to-End Traceability Process" width="100%"/>
  </a>
</p>

*Xem chi tiết đặc tả quy trình tại [`02_BPMN_E2E_Process.md`](docs/phase1_discovery/02_BPMN_E2E_Process.md) hoặc mở file nguồn [`BPMN_E2E_Process.drawio`](docs/assets/BPMN_E2E_Process.drawio).*

### 2.2. Kiến trúc ERD 4 Schema PostgreSQL 16 (23 Bảng — Clean Core Pipeline)
> Tách biệt **Logical References** ở tầng `staging` (12 bảng SAP-style cho phép nạp `raw_dirty/` trước khi DQ Gate chặn lỗi) và **Physical Foreign Keys** chặt chẽ ở `governance` (4 bảng), `canonical` (5 bảng hỗ trợ đồ thị phả hệ **N–N** & quy tắc chống cộng dồn trùng Mass Balance) và `integration` (2 bảng Retry Queue & Audit Log).

<p align="center">
  <a href="docs/assets/ERD_Staging_Canonical.png">
    <img src="docs/assets/ERD_Staging_Canonical.png" alt="4-Schema PostgreSQL 16 ERD Architecture" width="100%"/>
  </a>
</p>

*Xem chi tiết kiến trúc ERD và 4 Architecture Decision Records tại [`02_ERD_Architecture.md`](docs/phase2_architecture/02_ERD_Architecture.md) hoặc mở file nguồn [`ERD_Staging_Canonical.drawio`](docs/assets/ERD_Staging_Canonical.drawio).*

---

## 3. Kiến trúc giải pháp 4 khối chức năng

| Khối chức năng | Công nghệ hiện thực hóa (PoC) | Thành phần SAP tương đương |
| :--- | :--- | :--- |
| **Khối 1: Source ERP Layer** | PostgreSQL 16 (`staging.*` — 12 bảng mô phỏng `MARA`, `MARM`, `MEAN`, `T001W/L`, `LFA1/KNA1`, `MCH1`, `AUSP`, `EKKO`, `AFKO`, `MATDOC`, `LIKP`, `VEKP`) | **SAP S/4HANA Core** (`MM / PP / SD / QM / LE-HU`) & Standard OData APIs (`API_PRODUCT_SRV`, `API_BATCH_SRV`, `API_CLFN_BATCH_SRV`, `API_MATERIAL_DOCUMENT_SRV`) |
| **Khối 2: Data Governance & Canonical Model** | PostgreSQL (`governance.*` + `canonical.*`), Python DQ Validator (`DQ-01`..`DQ-10`), `dq_exceptions`, Cross-Reference `CHAR(14)/CHAR(13)` | **SAP Master Data Governance (MDG)** & **SAP Information Steward** |
| **Khối 3: Traceability & Batch Genealogy Engine** | Event Mapper (Movement Types → 5 CTE/KDE), PostgreSQL **`WITH RECURSIVE`** N–N Graph, Anti-Double-Counting Mass Balance (`0.00%` sai lệch) | **SAP Global Batch Traceability (SAP GBT on S/4HANA)** |
| **Khối 4: Integration Adapter & BI Analytics** | **FastAPI** Mock Endpoints (VNPC, Cổng TXNG, Nhãn điện tử) với Target-Scoped Idempotency (`409`), Retry Queue (`503`), Audit Log + **Power BI** (4 trang) | **SAP Integration Suite (SAP BTP)** & **SAP Analytics Cloud (SAC)** |

---

## 4. Điểm nhấn kỹ thuật & Tư duy tư vấn SAP

- **Clean Core & Zero-Cost Alignment:** Tương thích 1:1 với đặc tả OData API trên **SAP Business Accelerator Hub (`api.sap.com`)**, không phụ thuộc hệ thống SAP Cloud trả phí hay bị khóa API.
- **Đồ thị phả hệ lô N–N & Chống cộng dồn trùng:** Hỗ trợ đồng thời **Tách lô (`1→N`)** và **Gộp lô (`N→1`)** qua bảng cạnh `can_batch_genealogy` (`allocation_ratio`), trong khi giữ `can_cte_event_items` làm nguồn chuẩn duy nhất (SSOT) cho cân đối **Mass Balance** (`Sản xuất = Tồn kho + Đã giao + Phế phẩm 551 + Bay hơi ẩm`).
- **Tách bạch Master Data vs. Handling Unit:** `GTIN-13` (gói 250g/500g) & `GTIN-14` (thùng 20 gói) nằm ở `MARA`/`MEAN`; `SSCC-18` (Pa-lét) sinh động ở `VEKP-EXIDV`, với `100%` mã GS1 kiểm chứng hợp lệ **Mod-10**.
- **Bảo mật dữ liệu theo thiết kế (Privacy by Design):** Kiểm soát Whitelist/Blacklist bằng Pydantic `extra="forbid"`, bảo đảm `0%` dữ liệu thương mại nhạy cảm lọt ra API công khai và lưu vết Audit Trail tối thiểu **12 tháng sau HSD**.

---

## 5. Kho tài liệu Kiến trúc & Nghiệp vụ (Documentation Hub)

| Giai đoạn | Tài liệu / Đầu ra | Mô tả nội dung chính |
| :---: | :--- | :--- |
| **Phase 1** | [`01_Project_Charter.md`](docs/phase1_discovery/01_Project_Charter.md) | Bối cảnh pháp lý, 5 Gaps, Phân định SAP Standard vs Add-on, Scope & Quy mô MVP |
| **Phase 1** | [`02_BPMN_E2E_Process.md`](docs/phase1_discovery/02_BPMN_E2E_Process.md) | Quy trình 6 Swimlanes BPMN 2.0 + Bảng ánh xạ SAP T-Code / Movement Type ↔ CTE |
| **Phase 1** | [`03_SAP_OData_API_Alignment.md`](docs/phase1_discovery/03_SAP_OData_API_Alignment.md) | Đối chiếu 3 OData APIs chuẩn SAP + JSON Payloads mẫu + Fiori Checklist |
| **Phase 1** | [`04_CTE_KDE_Matrix.md`](docs/phase1_discovery/04_CTE_KDE_Matrix.md) • [`.xlsx`](docs/phase1_discovery/CTE_KDE_Matrix.xlsx) | Ma trận 5 CTE × 5W KDE, đối chiếu 9 vs 7 trường NĐ 37/372 & 3 cấp độ định danh |
| **Phase 1** | [`05_BRD_and_Use_Cases.md`](docs/phase1_discovery/05_BRD_and_Use_Cases.md) | 6 Stakeholders, `FR-01`..`FR-12`, `NFR-01`..`NFR-06`, 4 Use Cases (`UC-01`..`UC-04`) & RTM |
| **Phase 2** | [`01_Data_Dictionary.md`](docs/phase2_architecture/01_Data_Dictionary.md) | Master Data Inventory khóa cứng & Từ điển dữ liệu chi tiết 23 bảng PostgreSQL 16 |
| **Phase 2** | [`SAP_to_GS1_Mapping.xlsx`](docs/phase2_architecture/SAP_to_GS1_Mapping.xlsx) | Workbook 5 sheets ánh xạ SAP ↔ GS1 (đã kiểm chứng 22/22 mã Mod-10 = `TRUE`) |
| **Phase 2** | [`02_ERD_Architecture.md`](docs/phase2_architecture/02_ERD_Architecture.md) | ERD 2 lớp (`staging` Logical vs `governance`/`canonical`/`integration` Physical) & 4 ADRs |
| **Phase 2** | [`03_DQ_Rules_Catalog.md`](docs/phase2_architecture/03_DQ_Rules_Catalog.md) | Đặc tả `DQ-01`..`DQ-10` + `INT-01`/`INT-02`, DQ Score KPIs & Target-Scoped Idempotency |
| **Phase 2** | [`04_RACI_and_Data_Classification.md`](docs/phase2_architecture/04_RACI_and_Data_Classification.md) | Ma trận RACI 5×10, Chính sách bảo mật 3 tầng (Whitelist/Blacklist) & Mock Recall Governance |

---

## 6. Cấu trúc thư mục Repository

```text
Project_SAP_to_Vietnam_Traceability_Bridge/
├── docs/
│   ├── phase1_discovery/      # Project Charter, BPMN 2.0, OData Alignment, CTE/KDE Matrix, BRD
│   ├── phase2_architecture/   # Data Dictionary, SAP-GS1 Mapping (.xlsx), ERD, DQ Rules, RACI
│   ├── phase5_integration/    # OpenAPI Contract, Error Handling Design
│   ├── phase7_testing/        # Test Cases Matrix, Mock Recall Drill Report
│   ├── phase8_portfolio/      # CV Bullets, Interview Presentation
│   └── assets/                # Sơ đồ Draw.io & PNG (BPMN 2.0, 4-Schema ERD), Fiori/BI screenshots
├── data/
│   ├── raw_clean/             # Bộ CSV giả lập sạch (SAP-style)
│   └── raw_dirty/             # Bộ CSV cài cắm >= 10 lỗi quản trị dữ liệu
├── sql/                       # DDL Staging/Canonical & Genealogy Views (WITH RECURSIVE)
├── src/
│   ├── dq/                    # Data Quality Gates & Exception Logging
│   ├── mapping/               # Master Data Cross-Ref & CTE Event Mapper
│   └── integration/           # FastAPI Mock National Platform & Adapter Client
├── bi/                        # Power BI (.pbix) & DAX Definitions
├── tests/                     # Automated pytest suite
├── docker-compose.yml         # PostgreSQL 16 local service
├── .env.example               # Template biến môi trường kết nối DB
├── requirements.txt           # Danh sách thư viện Python
└── README.md
```

---

## 7. Tiến độ triển khai 8 Phase

| Phase | Nội dung chính | Đầu ra trọng tâm | Trạng thái |
| :---: | :--- | :--- | :---: |
| **Phase 1** | Discovery & Business Analysis | Project Charter, BPMN 2.0, OData Alignment, CTE/KDE Matrix, BRD & Use Cases | ✅ `Done` |
| **Phase 2** | Data Architecture & Governance | Data Dictionary, SAP-GS1 Mapping, 4-Schema ERD, DQ Rules Catalog, RACI & Privacy | ✅ `Done` |
| **Phase 3** | Synthetic ERP Dataset & Database Setup | CSV Clean/Dirty, SQL DDL, `seed_data.py`, Scenario Catalog | 🔄 `In Progress` |
| **Phase 4** | Data Governance Gate & Traceability Engine | `dq_validator.py`, `event_mapper.py`, `genealogy_views.sql` | ⏳ `Pending` |
| **Phase 5** | Integration Adapter & Mock National Platform | `API_Contract.yaml`, FastAPI Mock, Adapter Client (Idempotency/Retry) | ⏳ `Pending` |
| **Phase 6** | BI & Analytics Dashboard | `Traceability_Bridge_Analytics.pbix` (4 trang), DAX KPIs | ⏳ `Pending` |
| **Phase 7** | End-to-End Testing & Mock Recall Drill | `Test_Cases_Matrix.xlsx`, `pytest`, `Mock_Recall_Drill_Report.md` | ⏳ `Pending` |
| **Phase 8** | Portfolio Packaging & Interview Prep | Demo Video, CV Bullets, Slide phỏng vấn, dọn sạch repo | ⏳ `Pending` |

---

## 8. Khởi động nhanh môi trường PostgreSQL 16 (Local)

```bash
# 1. Tạo file biến môi trường cục bộ từ template
cp .env.example .env

# 2. Khởi chạy PostgreSQL 16 với Docker Compose (hoặc dùng PostgreSQL cài trực tiếp cổng 5432)
docker compose up -d
```
