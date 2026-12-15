<div align="center">

# SAP-to-Vietnam Traceability Bridge

**Clean Core Enterprise Proof of Concept (PoC): Bridging SAP S/4HANA (MM/PP/QM/SD/LE-HU) with Vietnam's National Traceability, E-Label & Digital Product Passport Framework**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render%20%2B%20Neon-15803D?style=for-the-badge&logo=render&logoColor=white)](https://sap-to-vietnam-traceability-bridge.onrender.com)
[![SAP S/4HANA Clean Core](https://img.shields.io/badge/SAP%20S%2F4HANA-Clean%20Core-0FAAFF?style=for-the-badge&logo=sap&logoColor=white)](docs/phase1_discovery/03_SAP_OData_API_Alignment.md)
[![PostgreSQL 16+](https://img.shields.io/badge/PostgreSQL-16%2B%20(4%20Schemas%20%2B%20BI)-336791?style=for-the-badge&logo=postgresql&logoColor=white)](docs/phase2_architecture/02_ERD_Architecture.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-OpenAPI%203.0.3-009688?style=for-the-badge&logo=fastapi&logoColor=white)](docs/phase5_integration/API_Contract.yaml)
[![Power BI](https://img.shields.io/badge/Power%20BI-4--Page%20Executive%20Dashboard-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)](#4-visual-showcase--4-page-power-bi-executive-dashboard)
[![Pytest 36/36 Passing](https://img.shields.io/badge/Pytest-36%2F36%20Passing-15803D?style=for-the-badge&logo=pytest&logoColor=white)](tests/test_web_and_copilot.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-1B365D?style=for-the-badge)](LICENSE)

---

**Author & Solution Architect:** **Lý Lê Minh (Minh Lê)**  
**Role Positioning:** SAP Functional Consultant (MM / PP / QM / SD) • Master Data Governance (MDG) • Clean Core Integration Architect  
[![GitHub](https://img.shields.io/badge/GitHub-minhllk24-181717?style=flat-square&logo=github)](https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge)
[![Notion Case Study](https://img.shields.io/badge/Notion-Executive%20Case%20Study-000000?style=flat-square&logo=notion)](https://copper-yttrium-347.notion.site/SAP-to-Vietnam-Traceability-Bridge-Clean-Core-Case-Study-a23a7e16eb4b8201aa8581f6df049f9d)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Lý%20Lê%20Minh-0A66C2?style=flat-square&logo=linkedin)](https://www.linkedin.com/in/lemonc00l/)

[**Live Demo Portal (`/portal`)**](https://sap-to-vietnam-traceability-bridge.onrender.com/portal) • [**Public E-Label QR (`/e-label`)**](https://sap-to-vietnam-traceability-bridge.onrender.com/e-label) • [**Swagger OpenAPI (`/docs`)**](https://sap-to-vietnam-traceability-bridge.onrender.com/docs) • [Notion Case Study](https://copper-yttrium-347.notion.site/SAP-to-Vietnam-Traceability-Bridge-Clean-Core-Case-Study-a23a7e16eb4b8201aa8581f6df049f9d) • [Project Charter](docs/phase1_discovery/01_Project_Charter.md) • [BPMN 2.0](docs/phase1_discovery/02_BPMN_E2E_Process.md) • [SAP OData Alignment](docs/phase1_discovery/03_SAP_OData_API_Alignment.md) • [4-Schema ERD](docs/phase2_architecture/02_ERD_Architecture.md) • [OpenAPI 3.0](docs/phase5_integration/API_Contract.yaml) • [Mock Recall Drill](docs/phase7_testing/Mock_Recall_Drill_Report.md) • [Interview Deck (.pptx)](docs/phase8_portfolio/Presentation_Slides_S2VT.pptx) • [CV & LinkedIn Bullets](docs/phase8_portfolio/01_CV_Project_Bullets.md)

> *Note: Hosted on Render Free Tier — if the instance has been idle for >15 minutes, the first request may take ~45–50 seconds to wake up.*

</div>

---

## 1. Executive Summary & Legal Context

Vietnamese agri-processing manufacturers running **SAP S/4HANA** already possess strong internal material accounting and batch control (`MM`, `PP`, `QM`, `SD`, `LE-HU`). However, standard ERP transactions alone **do not satisfy** Vietnam's 2025–2027 regulatory framework on supply chain traceability, public electronic labeling, and digital product passports:

- **Law No. 78/2025/QH15** (Product & Goods Quality — amended 2025)
- **Decree 37/2026/ND-CP** — specifically **Art. 23 Cl. 5 & Cl. 9** (9-field Regulator/Portal traceability dossier), **Art. 23 Cl. 7** (7-field Public Consumer E-Label incl. `product_image_url` & `applied_standard`), **Art. 52 Cl. 6 & Cl. 7** (no-login public consumer lookup & real-time public recall alerts), and **Art. 53 Cl. 3** (mandatory data & audit retention `>= expiry_date + 12 months`)
- **Decree 372/2026/ND-CP** — National Product Identification, Authentication & Traceability Platform issuing **GS1 Digital Link UIDs** (effective `01/01/2027`)
- **TCVN 12850:2019**, **TCVN 13274:2020**, **TCVN 13275:2020** — General traceability requirements, GS1 code formatting (`Mod-10`, `AI 00/01/10/251`), and data carriers

This PoC models the end-to-end operations of **Tổ hợp Chế biến Thanh long Long Châu** (*Xã Thuận Mỹ, Tỉnh Tây Ninh `(Long An cũ)` — SAP Plant `VN01`, Storage Locations `SL01` & `SL02`*) processing fresh red/white dragon fruit into vacuum-packed heat-pump dried dragon fruit (`250g`/`500g` retail pouches, `20-pack` cartons, `SSCC-18` pallets), implemented strictly as a **Clean Core Side-by-Side Bridge** without modifying standard SAP S/4HANA core tables.

---

## 2. The 5 ERP-to-National Traceability Gaps

| Gap | Enterprise Problem in Standard SAP S/4HANA | Clean Core Solution in This PoC |
| :---: | :--- | :--- |
| **GAP 1 — Data Model** | SAP relies on internal keys (`MATNR`, `WERKS`, `LGORT`, `CHARG`, `LIFNR`, `KUNNR`), whereas national portals require GS1 identifiers (`GTIN-13/14`, `GLN-13`, `SSCC-18`). | MDG Cross-Reference layer (`governance.xref_*`) enforcing fixed `CHAR(14)` / `CHAR(13)` / `CHAR(18)` strings with **GS1 Mod-10** validation, cleanly separating Master Data (`GTIN` in `MARA`/`MEAN`) from dynamic Logistics Handling Units (`SSCC-18` in `VEKP-EXIDV`). |
| **GAP 2 — Event Semantics** | ERP logs discrete inventory movements (`Mvt 101, 311, 261, 551, 601`); TCVN 12850 / EPCIS 2.0 requires **5 Critical Tracking Events (CTEs)** with **5W KDEs** and full lot genealogy. | **Event Mapper** consolidates `261 + 551 + Moisture Process Loss + 101` per `AUFNR` into `TRANSFORMATION` CTEs, builds an **N–N Batch Genealogy Graph** (`WITH RECURSIVE`) supporting both **Split (`1→N`)** and **Merge (`N→1`)**, and enforces `0.000 KG` Mass Balance from SSOT `can_cte_event_items`. |
| **GAP 3 — Identity & Trust (3 Tiers)** | Ambiguity between internal ERP codes, enterprise-issued GS1 barcodes, and national-level authenticated UIDs. | Explicit 3-tier hierarchy: **Tier 1 (SAP Internal Keys)** → **Tier 2 (Enterprise GS1 Prefix `893` registered on VNPC)** → **Tier 3 (National GS1 Digital Link UID `https://id.txng.gov.vn/...` per Decree 372)**. |
| **GAP 4 — Integration & Privacy** | Point-to-point ERP interfaces risk tight coupling, duplicate writes, outage data loss, and leaking commercial pricing/B2B data onto public QR labels. | Side-by-side **Integration Adapter** with strict Pydantic v2 Whitelist (`extra="forbid"`) separating **7-field Public Consumer E-Label** vs. **9-field Regulator Dossier**, blocking **Blacklist** commercial fields (`unit_price_vnd`, `contract_value_vnd`), Target-Scoped `X-Idempotency-Key` (`HTTP 409`), and Exponential Backoff Retry Queue + DLQ (`HTTP 503`). |
| **GAP 5 — Governance & Recall** | Missing automated DQ quarantine gates, RACI accountability, 12-month post-expiry audit trail, and instant cross-system recall synchronization. | **10 DQ Gate Rules (`DQ-01..DQ-10`)** blocking dirty records into `governance.dq_exceptions`, 5×10 RACI matrix, append-only `int_audit_log` (`retention_until_date >= vfdat + 12m`), and one-click `POST /recall-alert` syncing `RECALLED` status to PostgreSQL and public E-Labels. |

---

## 3. SAP Ecosystem Alignment & Clean Core 4-Block Architecture

| Architecture Block | PoC Implementation (Zero-Cost Local Stack) | SAP S/4HANA & BTP Production Equivalent |
| :--- | :--- | :--- |
| **Block 1 — Source ERP Layer** | PostgreSQL `staging.*` (12 SAP-aligned tables mirroring `MARA`, `MARM`, `MEAN`, `T001W/L`, `LFA1/KNA1`, `MCH1`, `AUSP`, `EKKO`, `AFKO`, `MATDOC`, `LIKP`, `VEKP`) | **SAP S/4HANA Core** (`MM / PP / QM / SD / LE-HU`) & Standard OData APIs (`API_PRODUCT_SRV`, `API_BATCH_SRV`, `API_CLFN_BATCH_SRV`, `API_MATERIAL_DOCUMENT_SRV`) |
| **Block 2 — Governance & MDG Gate** | PostgreSQL `governance.*` (4 tables) + Python DQ Validator (`DQ-01..DQ-10`, GS1 Mod-10 & AI 10) + Quarantine Exceptions | **SAP Master Data Governance (MDG)** & **SAP Information Steward** |
| **Block 3 — Traceability & Genealogy Engine** | PostgreSQL `canonical.*` (5 tables) + Event Mapper (5 CTEs / 7 N–N edges with residual adjustment) + `WITH RECURSIVE` Views (`sql/genealogy_views.sql`) | **SAP Global Batch Traceability (SAP GBT on S/4HANA)** |
| **Block 4 — Integration Adapter & BI** | **FastAPI** Mock National Platform (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) + Resilient Adapter (`409` Idempotency, `503` Retry Queue/DLQ, Audit Log) + **Power BI** (`schema bi` 14 Star Schema Views) | **SAP Integration Suite (SAP BTP Cloud Integration, Data Store, DLQ, MPL)** & **SAP Analytics Cloud (SAC)** |
| **Release `v1.1.0` — Web Portal & AI Copilot** | Clean Core **SAP CSV Extract Drop Zone** (`/portal`), Mobile-First **Public Consumer E-Label QR UI** (`/e-label`), & **Read-Only AI Traceability Copilot** (`/api/v1/copilot/ask`, 3 SQL Tools `readonly=True`) | **SAP BTP File Adapter / AL11 Drop Zone**, Public Consumer QR Microsite, & **SAP Joule Read-Only Pattern** |

### 3.1. End-to-End Business Process (BPMN 2.0 — 6 Swimlanes)
> Covers farm intake (`Z_PUC_CODE`, `VietGAP`/`GlobalGAP`) → `MIGO 101` at `SL01` → `QA32` → `MIGO 311` (`SL01 → SL02`) → **1 Production Order (`CO01`/`AFKO`) encapsulating 11 heat-pump drying operations** (`261` + `551` + moisture evaporation + `101`, Split `1→N` & Merge `N→1`) → `GTIN-14` cartons & `SSCC-18` pallets → `VL02N 601` → **DQ Gate & Integration Adapter** → VNPC / National TXNG / E-Label.

<p align="center">
  <a href="docs/assets/BPMN_E2E_Process.png">
    <img src="docs/assets/BPMN_E2E_Process.png" alt="BPMN 2.0 End-to-End Traceability Process" width="100%"/>
  </a>
</p>

### 3.2. Two-Layer Clean Core Data Architecture (4-Schema PostgreSQL ERD — 23 Tables)
> Enforces **Constraint Isolation**: `staging` (12 tables, `0` Physical FKs / `0` CHECKs) absorbs 100% of dirty ERP extracts before DQ validation, whereas `governance` (4), `canonical` (5), and `integration` (2) lock down integrity with **13 Physical FKs, 5 UKs, 30 CHECKs, and 40 Indexes**.

<p align="center">
  <a href="docs/assets/ERD_Staging_Canonical.png">
    <img src="docs/assets/ERD_Staging_Canonical.png" alt="4-Schema PostgreSQL ERD Architecture" width="100%"/>
  </a>
</p>

---

## 4. Visual Showcase — 4-Page Power BI Executive Dashboard

Connected via Import mode to PostgreSQL **`schema bi`** (**14 Star Schema Views**: 6 `dim_*` + 8 `fact_*`/`kpi_*`, **12 single-direction `1:*` relationships**, **0 `[RESTRICTED]` columns**, and DAX `SUMX(VALUES(...), CALCULATE(MAX(...)))` anti-double-counting protection). Source file: [`bi/Traceability_Bridge_Analytics.pbix`](bi/Traceability_Bridge_Analytics.pbix) • DAX Library: [`bi/KPI_Definitions_DAX.md`](bi/KPI_Definitions_DAX.md) • Theme: [`bi/sap_traceability_theme.json`](bi/sap_traceability_theme.json).

### Page 1 — Data Quality Gate & Master Data Governance (`UC-02`)
> Demonstrates the MDG Gate catching **16 isolated `CRITICAL` faults across all 10/10 rules (`DQ-01..DQ-10`)** (`DQ Pass Rate: 88.49%`, `Valid GTIN-14: 57.14%`, `Valid GLN-13: 100.00%`) with **0 False Positives** on the 103 clean baseline records.

![Page 1 — Data Quality Gate & Master Data Governance](bi/screenshots/page1_dq_mdg_health.png)

### Page 2 — End-to-End Traceability & 2-Stage Mass Balance (`UC-01`)
> Reconciles both stages to **`0.000 KG` variance (`0.00%`)**: Stage 1 Production (`3,600.000 KG` raw input = `430.000 KG` dried FG + `275.000 KG` physical scrap `551` + `2,895.000 KG` moisture evaporation; avg yield `11.94%`) and Stage 2 Finished Goods (`430.000 KG` = `250.000 KG` shipped `601` + `180.000 KG` on-hand `SL02`), across **33 EPCIS 2.0 CTE events**.

![Page 2 — End-to-End Traceability & 2-Stage Mass Balance](bi/screenshots/page2_traceability_mass_balance.png)

### Page 3 — Interactive Batch Recall Simulator (`UC-04` — Mock Recall Drill)
> Live simulation selecting raw batch **`RM20261101R01 (VN-LAOT-0045)`** (Split `1→N`): instantly isolates **2 affected FG batches (`120.000 KG`)** — quarantining **`70.000 KG`** on-hand at `SL02` (including unsold sibling batch `FG20261103R02` = `60.000 KG`) and tracing **`50.000 KG`** shipped to `CUS-VN-001` (`Delivery 80000501`, `SSCC-18: 089360123400000013`) with **`100.00%`** Mass Balance and anti-double-counting verified on merged batch `FG20261104M01` (`70.000 KG`, not `140.000 KG`).

![Page 3 — Interactive Batch Recall Simulator](bi/screenshots/page3_recall_simulator.png)

### Page 4 — Integration & Resilience Monitoring (`UC-03`)
> Tracks **86 total API dispatch calls** across 3 destination systems (`47 SUCCESS`, `33 RETRY_503`, `6 SKIPPED_409`), proving **`100.00%` Final Unique Delivery Rate (`47/47`)**, **`100.00%` Retry Queue Recovery (`33/33 SUCCEEDED`)**, **`0` Dead Letter Queue**, live GS1 Digital Link UIDs (`https://id.txng.gov.vn/...`), and **`retention_until_date`** compliance (`>= HSD + 12 months`).

![Page 4 — Integration & Resilience Monitoring](bi/screenshots/page4_integration_monitoring.png)

---

## 5. Verified Metrics & Quality Evidence

| Verification Dimension | Verified Result | Audit Evidence |
| :--- | :--- | :--- |
| **Database Architecture** | **4 core schemas / 23 tables** + **1 BI schema / 14 Star Schema views** (`13` FKs, `30` CHECKs, `40` Indexes) | [`sql/schema_staging.sql`](sql/schema_staging.sql) • [`sql/schema_canonical.sql`](sql/schema_canonical.sql) • [`sql/bi_star_schema_views.sql`](sql/bi_star_schema_views.sql) |
| **Automated End-to-End Tests (`pytest`)** | **`30/30 PASSED` (`0 FAILED`, `100.00%`)** — `18` Core (`UC-01..UC-04`) + `12` Web Portal & Read-Only AI Copilot (`pyrefly: 0 errors`) | [`tests/test_pipeline.py`](tests/test_pipeline.py) • [`tests/test_web_and_copilot.py`](tests/test_web_and_copilot.py) • [`Test_Cases_Matrix.xlsx`](docs/phase7_testing/Test_Cases_Matrix.xlsx) • [`Test_Execution_Results.md`](docs/phase7_testing/Test_Execution_Results.md) |
| **Data Quality Gate (`DQ-01..DQ-10`)** | **16/16 isolated faults blocked** (`10/10` rules), **0 False Positives**, **0 dirty records** leaked to Canonical | [`src/dq/dq_validator.py`](src/dq/dq_validator.py) • [`03_DQ_Rules_Catalog.md`](docs/phase2_architecture/03_DQ_Rules_Catalog.md) |
| **2-Stage Mass Balance Accuracy** | **`0.000 KG` (`0.00%`) variance** across `4/4` production orders (`3,600 KG`) and `6/6` FG batches (`430 KG`) | [`sql/genealogy_views.sql`](sql/genealogy_views.sql) • [`01_Clean_Dataset_Specification.md`](docs/phase3_dataset/01_Clean_Dataset_Specification.md) |
| **Mock Recall Drill (`MRD-2026-001`)** | **`0.90s`** end-to-end execution vs. **`< 5 min` (`300s`) SLA** — `100.00%` reconciliation + live `RECALLED` E-Label | [`Mock_Recall_Drill_Report.md`](docs/phase7_testing/Mock_Recall_Drill_Report.md) |
| **Integration Resilience & Privacy** | **`47/47`** duplicate blocked (`HTTP 409`), **`33/33`** outage recovered (`HTTP 503`), **`0`** restricted/B2B leaks in JSONB & BI | [`Error_Handling_Design.md`](docs/phase5_integration/Error_Handling_Design.md) • [`API_Contract.yaml`](docs/phase5_integration/API_Contract.yaml) |

### 5.1. Release `v1.1.0` Extensions — Clean Core Web Portal, Public E-Label QR & Read-Only AI Copilot
**Public Live Demo (Render + Neon PostgreSQL):** [`/portal`](https://sap-to-vietnam-traceability-bridge.onrender.com/portal) • [`/e-label`](https://sap-to-vietnam-traceability-bridge.onrender.com/e-label) • [`/docs`](https://sap-to-vietnam-traceability-bridge.onrender.com/docs) *(Note: Hosted on Render Free Tier — if the instance has been idle for >15 minutes, the first request may take ~45–50 seconds to wake up.)*

Running the single FastAPI server exposes three Clean Core operational extensions alongside `/docs` without introducing Shadow IT or modifying ERP core semantics:
- **SAP CSV Extract Drop Zone ([`/portal`](src/web/portal_router.py)):** Mimics an **SAP AL11 / BTP File Adapter** drop zone (Base Clean + Overlay isolation under `data/runtime_uploads/`), validating filenames & 100% column headers before triggering ETL + 14 BI Views + in-process API Sync (`0` single-worker deadlock) and offering 1-click Live Mock Recall (`UC-04`).
- **Public Consumer E-Label QR UI ([`/e-label`](src/web/templates/elabel_index.html)):** Auto-hydrates all 6 FERT batches from PostgreSQL, renders inline SVG QR codes (`segno`), enforces Decree 37 Art. 23 Cl. 7 (7 public fields, **0** B2B/commercial data, no login per Art. 52 Cl. 6), and flips live to a red **`RECALLED`** warning banner (Art. 52 Cl. 7).
- **Read-Only AI Traceability Copilot ([`POST /api/v1/copilot/ask`](src/copilot/traceability_copilot.py) — SAP Joule Pattern):** Enforces PostgreSQL `conn.set_session(readonly=True, autocommit=True)` across 3 grounded SQL tools (`tool_dq_triage` with SAP T-Codes `MM02`/`BP`/`MSC2N`/`MIGO`/`CO02`, `tool_recall_briefing`, `tool_integration_health`), Dual Mode (`Gemini REST API` with instant zero-cost `deterministic_fallback`), and 2-layer guardrails refusing commercial pricing & DB write/delete requests (`guardrail_refusal`).

---

## 6. Quick Start (Run Full Demo in < 10 Minutes)

### Prerequisites
- **Python 3.11+** (verified on Python `3.14.2`)
- **PostgreSQL 16+** via Docker Desktop (`docker-compose.yml`) or local Windows/Linux PostgreSQL on port `5432`
- *(Optional for BI viewing)* **Power BI Desktop** (Windows)

### Step-by-Step Execution

```powershell
# 1. Clone repository
git clone https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge.git
cd SAP-to-Vietnam-Traceability-Bridge

# 2. Configure local PostgreSQL credentials (never commit .env)
copy .env.example .env

# 3. Start PostgreSQL 16 via Docker Compose (or use your local PostgreSQL on localhost:5432)
docker compose up -d

# 4. Install Python dependencies
py -m pip install -r requirements.txt

# 5. Prepare full BI Showcase dataset (Seeds DB, runs DQ Gate, Mappers, in-process 503/409 Sync & 14 BI Views)
py -m src.prepare_bi_demo

# 6. Run the full 30-case automated E2E test suite (18 Core + 12 Web & AI Copilot)
py -m pytest -v

# 7. Restore BI Showcase state after pytest (so Power BI & Web Portal show full data live)
py -m src.prepare_bi_demo
```

### Interactive Web Portal, Public E-Label QR, AI Copilot & Swagger UI
```powershell
# Start unified FastAPI server (Web Portal + Public E-Label QR + AI Copilot + Mock National API)
py -m uvicorn src.integration.mock_national_api:app --host 127.0.0.1 --port 8000
```
- Open **`http://127.0.0.1:8000/portal`** for the **SAP CSV Extract Drop Zone**, Live Mock Recall trigger, and **Read-Only AI Traceability Copilot** widget (4 one-click SAP/traceability prompts).
- Open **`http://127.0.0.1:8000/e-label`** to scan inline SVG QR codes and inspect mobile-first **Public Consumer E-Labels** (no login, Decree 37 Art. 23 Cl. 7 & Art. 52 Cl. 6–7).
- Open **`http://127.0.0.1:8000/docs`** to test all OpenAPI 3.0.3 endpoints including **`POST /api/v1/copilot/ask`**, Public E-Label, Regulator View, and Fault Injection (`409`/`503`).
- *(Optional CLI sync)* Run `py -m src.integration.destination_adapter sync --base-url http://127.0.0.1:8000` in a second terminal to push 47 live API messages (`8 VNPC, 33 CTE, 6 E-Label`).
- Open **`bi/Traceability_Bridge_Analytics.pbix`** in Power BI Desktop and click **Refresh** to interact live with all 4 pages.

---

## 7. Project Structure & Documentation Hub

### 7.1. Repository Directory Tree
```text
SAP-to-Vietnam-Traceability-Bridge/
├── bi/                                # Power BI (.pbix), Corporate Theme JSON, DAX Guide & 4 Dashboard PNGs
├── data/
│   ├── raw_clean/                     # 12 SAP-style clean CSVs (103 rows, 0.00% Mass Balance variance)
│   ├── raw_dirty/                     # 12 dirty CSVs (103 clean + 36 isolated faults) & 409/503 fault JSON
│   └── reference/                     # Official 10-entry GS1 GLN-13 registry (gln_registry.csv)
├── docs/
│   ├── assets/                        # BPMN 2.0 & 4-Schema ERD (.drawio & .png)
│   ├── legal_references/              # Official Vietnam Decree 37/372, TCVN 12850/13274/13275 & training slides
│   ├── phase1_discovery/              # Project Charter, BPMN Spec, SAP OData Alignment, CTE/KDE Matrix, BRD
│   ├── phase2_architecture/           # Data Dictionary, SAP-GS1 Mapping (.xlsx), ERD, DQ Rules, RACI & Privacy
│   ├── phase3_dataset/                # Clean Dataset Spec & Fault Scenario Catalog
│   ├── phase5_integration/            # OpenAPI 3.0.3 Contract, Sample Payloads & Error Handling Design
│   ├── phase7_testing/                # Test Cases Matrix (.xlsx), Mock Recall Drill Report, Execution Results
│   └── phase8_portfolio/              # CV/LinkedIn Bullets, Notion Case Study & 12-Slide Presentation (.pptx)
├── sql/                               # PostgreSQL DDL (staging/canonical), Recursive Views & BI Star Schema
├── src/
│   ├── copilot/                       # Read-Only SQL Tools (readonly=True) & Dual-Mode AI Copilot (SAP Joule)
│   ├── dq/                            # GS1 Mod-10 utilities & 10-Rule Data Quality Gate
│   ├── mapping/                       # Idempotent Master Mapper & CTE/N-N Genealogy Event Mapper
│   ├── integration/                   # Strict Pydantic v2 Schemas, FastAPI Mock Server & Resilient Adapter
│   └── web/                           # Clean Core Web Portal (/portal) & Public Consumer E-Label QR UI (/e-label)
├── tests/                             # 30-case Automated Pytest Suite (test_pipeline.py + test_web_and_copilot.py)
├── docker-compose.yml                 # Local PostgreSQL 16 container definition
├── LICENSE                            # MIT License (Copyright © 2026 Lý Lê Minh / Minh Lê)
└── requirements.txt                   # Reproducible Python dependencies
```

### 7.2. 9-Phase Delivery Roadmap & Documentation Links

| Phase | Scope & Key Deliverables | Key Documents | Status |
| :---: | :--- | :--- | :---: |
| **Phase 1** | Discovery & Business Analysis | [`01_Project_Charter.md`](docs/phase1_discovery/01_Project_Charter.md) • [`02_BPMN_E2E_Process.md`](docs/phase1_discovery/02_BPMN_E2E_Process.md) • [`03_SAP_OData_API_Alignment.md`](docs/phase1_discovery/03_SAP_OData_API_Alignment.md) • [`04_CTE_KDE_Matrix.md`](docs/phase1_discovery/04_CTE_KDE_Matrix.md) ([`.xlsx`](docs/phase1_discovery/CTE_KDE_Matrix.xlsx)) • [`05_BRD_and_Use_Cases.md`](docs/phase1_discovery/05_BRD_and_Use_Cases.md) | ✅ `Done` |
| **Phase 2** | Data Architecture & Governance | [`01_Data_Dictionary.md`](docs/phase2_architecture/01_Data_Dictionary.md) • [`SAP_to_GS1_Mapping.xlsx`](docs/phase2_architecture/SAP_to_GS1_Mapping.xlsx) • [`02_ERD_Architecture.md`](docs/phase2_architecture/02_ERD_Architecture.md) • [`03_DQ_Rules_Catalog.md`](docs/phase2_architecture/03_DQ_Rules_Catalog.md) • [`04_RACI_and_Data_Classification.md`](docs/phase2_architecture/04_RACI_and_Data_Classification.md) | ✅ `Done` |
| **Phase 3** | Synthetic ERP Dataset & DB Setup | [`01_Clean_Dataset_Specification.md`](docs/phase3_dataset/01_Clean_Dataset_Specification.md) • [`02_Scenario_Catalog.md`](docs/phase3_dataset/02_Scenario_Catalog.md) • [`src/seed_data.py`](src/seed_data.py) • [`data/reference/gln_registry.csv`](data/reference/gln_registry.csv) | ✅ `Done` |
| **Phase 4** | DQ Gate & Traceability Engine | [`src/dq/dq_validator.py`](src/dq/dq_validator.py) • [`src/mapping/master_mapper.py`](src/mapping/master_mapper.py) • [`src/mapping/event_mapper.py`](src/mapping/event_mapper.py) • [`sql/genealogy_views.sql`](sql/genealogy_views.sql) • [`src/run_pipeline.py`](src/run_pipeline.py) | ✅ `Done` |
| **Phase 5** | Integration Adapter & Mock Platform | [`API_Contract.yaml`](docs/phase5_integration/API_Contract.yaml) • [`01_Sample_Payloads_and_Compliance.md`](docs/phase5_integration/01_Sample_Payloads_and_Compliance.md) • [`Error_Handling_Design.md`](docs/phase5_integration/Error_Handling_Design.md) • [`mock_national_api.py`](src/integration/mock_national_api.py) • [`destination_adapter.py`](src/integration/destination_adapter.py) | ✅ `Done` |
| **Phase 6** | Power BI Star Schema & Analytics | [`sql/bi_star_schema_views.sql`](sql/bi_star_schema_views.sql) • [`src/prepare_bi_demo.py`](src/prepare_bi_demo.py) • [`KPI_Definitions_DAX.md`](bi/KPI_Definitions_DAX.md) • [`Traceability_Bridge_Analytics.pbix`](bi/Traceability_Bridge_Analytics.pbix) | ✅ `Done` |
| **Phase 7** | End-to-End Testing & Mock Recall | [`tests/test_pipeline.py`](tests/test_pipeline.py) • [`Test_Cases_Matrix.xlsx`](docs/phase7_testing/Test_Cases_Matrix.xlsx) • [`Mock_Recall_Drill_Report.md`](docs/phase7_testing/Mock_Recall_Drill_Report.md) • [`Test_Execution_Results.md`](docs/phase7_testing/Test_Execution_Results.md) | ✅ `Done` |
| **Phase 8** | Portfolio Packaging & Interview Prep | [`01_CV_Project_Bullets.md`](docs/phase8_portfolio/01_CV_Project_Bullets.md) • [`Presentation_Slides_S2VT.pptx`](docs/phase8_portfolio/Presentation_Slides_S2VT.pptx) • [`03_Notion_Case_Study.md`](docs/phase8_portfolio/03_Notion_Case_Study.md) ([Live Notion](https://copper-yttrium-347.notion.site/SAP-to-Vietnam-Traceability-Bridge-Clean-Core-Case-Study-a23a7e16eb4b8201aa8581f6df049f9d)) *(Video Demo: Optional)* | ✅ `Done` |
| **Phase 9** | `v1.1.0` — Clean Core Web Portal & Read-Only AI Copilot | [`src/web/portal_router.py`](src/web/portal_router.py) • [`src/copilot/sql_tools.py`](src/copilot/sql_tools.py) • [`src/copilot/traceability_copilot.py`](src/copilot/traceability_copilot.py) • [`tests/test_web_and_copilot.py`](tests/test_web_and_copilot.py) | ✅ `Done` |

*Regulatory library archived in [`docs/legal_references/README.md`](docs/legal_references/README.md).*

---

## 8. Transparent PoC Boundaries & Phase 2 Production Roadmap

| Layer | Implemented In-Scope (PoC) | Controlled Simulation (Mocked) | Phase 2 Production Roadmap (Live SAP Enterprise) |
| :--- | :--- | :--- | :--- |
| **SAP S/4HANA ERP** | Exact SAP table/field semantics (`MARA`, `MARM`, `MEAN`, `MCH1`, `AUSP`, `MATDOC`, `VEKP`) & OData payload mapping | Synthetic Clean (`103` rows) & Dirty (`139` rows) CSV extracts loaded into `staging.*` | Live OData v2/v4 polling or SAP Event Mesh (`API_MATERIAL_DOCUMENT_SRV`, `API_BATCH_SRV`, `API_CLFN_BATCH_SRV`) |
| **National Platforms** | Full OpenAPI 3.0.3 contract, strict Pydantic v2 Whitelist/Blacklist, GS1 Digital Link UID issuance, 9-field vs 7-field separation | In-memory FastAPI Mock Server (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) + controlled `HTTP 409`/`503` fault injection | Production OAuth2/mTLS endpoints on official **VNPC (`vnpc.gs1.gov.vn`)** & Vietnam National TXNG Platform (post `01/01/2027`) |
| **Recall & Inventory Lock** | Two-way `WITH RECURSIVE` trace, `100.00%` Mass Balance, `POST /recall-alert` syncing PostgreSQL & public E-Labels | Local PostgreSQL `can_batches.recall_status = 'RECALLED'` update | Automatic SAP S/4HANA **`Mvt 344` (`Unrestricted → Blocked Stock`)** via `API_MATERIAL_DOCUMENT_SRV` + B2B EDI/Email recall notifications |
| **Middleware & BI** | Python Adapter, PostgreSQL Retry Queue/DLQ, Append-only Audit Log, Power BI 4-page Star Schema | Local PostgreSQL + Power BI Desktop Import mode | **SAP BTP Integration Suite** (Cloud Integration iFlows, Data Store, JMS DLQ, MPL), **SAP Analytics Cloud (SAC)**, & optional video walkthrough (`Demo_Walkthrough.mp4`) |

---

## 9. License & Attribution

This project is released under the **[MIT License](LICENSE)** — Copyright © 2026 **Lý Lê Minh (Minh Lê)**.

### Citation & Attribution
If you reference, fork, or reuse any part of this Clean Core architecture, SAP-to-GS1 mapping, SQL genealogy model, DQ rule catalog, or compliance design in academic work, consulting proposals, or technical implementations, please include clear attribution to the original author:

> **Lý Lê Minh (Minh Lê)** — *SAP-to-Vietnam Traceability Bridge: Clean Core PoC for SAP S/4HANA, MDG & Vietnam Decree 37/372 National Traceability* (2026). GitHub: `https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge` • Notion Case Study: `https://copper-yttrium-347.notion.site/SAP-to-Vietnam-Traceability-Bridge-Clean-Core-Case-Study-a23a7e16eb4b8201aa8581f6df049f9d` • LinkedIn: `https://www.linkedin.com/in/lemonc00l/`.
