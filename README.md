# SAP-to-Vietnam Traceability Bridge

> **A Proof of Concept (PoC) for ERP Data Integration, Master Data Governance (MDG), and Supply Chain Traceability**  
> **Định vị Portfolio:** SAP Functional Consultant (MM/SCM) • Master Data Governance (MDG) • Enterprise Integration

---

## 1. Tổng quan & Định vị dự án

**SAP-to-Vietnam Traceability Bridge** là bản Proof of Concept (PoC) thiết kế theo nguyên lý **Clean Core & Side-by-Side Extensibility**, giải quyết khoảng trống tích hợp và quản trị dữ liệu giữa hệ thống **SAP S/4HANA ERP** và hành lang pháp lý mới về định danh, truy xuất nguồn gốc (TXNG), nhãn điện tử và hộ chiếu số sản phẩm tại Việt Nam (**Luật 78/2025/QH15**, **Nghị định 37/2026/NĐ-CP**, **Nghị định 372/2026/NĐ-CP**, **TCVN 12850/13274/13275**).

- **Bối cảnh ngành hàng:** Nhà máy chế biến thanh long sấy tại Việt Nam (Synthetic Data theo chuẩn schema bảng SAP S/4HANA).
- **Mục tiêu cốt lõi:** Chứng minh năng lực thiết kế đặc tả tích hợp (Interface WRICEF), chuẩn hóa ánh xạ SAP ↔ GS1 (`GTIN`, `GLN`, `SSCC`), xây dựng cổng kiểm soát chất lượng dữ liệu (Data Quality Gates), dựng đồ thị phả hệ lô đa cấp N–N (Batch Genealogy) và diễn tập thu hồi (Mock Recall) cân đối 100% khối lượng (Mass Balance).

---

## 2. Kiến trúc giải pháp 4 khối chức năng

| Khối chức năng | Công nghệ PoC | Thành phần SAP tương đương |
| :--- | :--- | :--- |
| **Khối 1: Source ERP Layer** | PostgreSQL Staging Tables mô phỏng `MARA`, `MEAN`, `T001W`, `MCH1`, `EKKO`, `AFKO`, `MATDOC`, `LIKP` | SAP S/4HANA Core MM/PP/SD/QM Standard Tables & Transactions |
| **Khối 2: Data Governance & Canonical Model** | PostgreSQL Cross-Reference & Canonical Schema, Python DQ Validator, bảng `dq_exceptions` | SAP Master Data Governance (MDG-M / MDG-BP) & SAP Information Steward |
| **Khối 3: Traceability & Batch Genealogy Engine** | Event Mapper (Movement Types → CTE/KDE), PostgreSQL `WITH RECURSIVE` N–N Graph, Mass Balance | SAP Global Batch Traceability (SAP GBT on S/4HANA) |
| **Khối 4: Integration Adapter & BI Analytics** | FastAPI Mock Endpoints (VNPC, Cổng TXNG, Nhãn điện tử) với Idempotency/Retry/Audit Log + Power BI (4 trang) | SAP Integration Suite (SAP BTP) & SAP Analytics Cloud (SAC) / CDS Views |

---

## 3. Tech Stack

- **Database:** PostgreSQL 16 (`postgres:16-alpine` qua Docker Compose)
- **Data Governance, ETL & Integration:** Python (`pandas`, `sqlalchemy`, `psycopg2-binary`, `pydantic`, `fastapi`, `uvicorn`, `httpx`)
- **Automated Testing:** `pytest`
- **BI & Analytics:** Power BI Desktop (Star Schema, DAX)

---

## 4. Cấu trúc thư mục Repository

```text
Project_SAP_to_Vietnam_Traceability_Bridge/
├── docs/
│   ├── phase1_discovery/      # Project Charter, BRD, BPMN 2.0, CTE/KDE Matrix
│   ├── phase2_architecture/   # Data Dictionary, SAP-GS1 Mapping, ERD, DQ Rules, RACI
│   ├── phase5_integration/    # OpenAPI Contract, Error Handling Design
│   ├── phase7_testing/        # Test Cases Matrix, Mock Recall Drill Report
│   ├── phase8_portfolio/      # CV Bullets, Interview Presentation
│   └── assets/                # Sơ đồ, ảnh chụp Fiori/Dashboard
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

## 5. Tiến độ triển khai 8 Phase

| Phase | Nội dung chính | Đầu ra trọng tâm | Trạng thái |
| :---: | :--- | :--- | :---: |
| **Phase 1** | Discovery & Business Analysis | Project Charter, BRD, BPMN 2.0, Ma trận CTE/KDE | `In Progress` |
| **Phase 2** | Data Architecture & Governance | Data Dictionary, SAP-GS1 Mapping, ERD, DQ Rules, RACI | `Pending` |
| **Phase 3** | Synthetic ERP Dataset & Database Setup | CSV Clean/Dirty, SQL DDL, `seed_data.py`, Scenario Catalog | `Pending` |
| **Phase 4** | Data Governance Gate & Traceability Engine | `dq_validator.py`, `event_mapper.py`, `genealogy_views.sql` | `Pending` |
| **Phase 5** | Integration Adapter & Mock National Platform | `API_Contract.yaml`, FastAPI Mock, Adapter Client (Idempotency/Retry) | `Pending` |
| **Phase 6** | BI & Analytics Dashboard | `Traceability_Bridge_Analytics.pbix` (4 trang), DAX KPIs | `Pending` |
| **Phase 7** | End-to-End Testing & Mock Recall Drill | `Test_Cases_Matrix.xlsx`, `pytest`, `Mock_Recall_Drill_Report.md` | `Pending` |
| **Phase 8** | Portfolio Packaging & Interview Prep | README hoàn chỉnh, Demo Video, CV Bullets, Slide phỏng vấn | `Pending` |

---

## 6. Khởi động nhanh môi trường PostgreSQL (Local)

```bash
cp .env.example .env
docker compose up -d
```
