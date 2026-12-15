# CV PROJECT BULLETS, LINKEDIN KIT & 30-SECOND ELEVATOR PITCH

**Tác giả / Ứng viên:** **Lý Lê Minh (Minh Lê)**  
**Định vị mục tiêu:** Fresher / Intern **SAP Functional Consultant (MM / SCM)** • **SAP Master Data Governance (MDG)** • **Business Process Analyst (BPA)**  
**Dự án:** **SAP-to-Vietnam Traceability Bridge** (Clean Core Enterprise PoC)  
**GitHub:** `https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge` • **Live Demo:** `https://sap-to-vietnam-traceability-bridge.onrender.com` • **LinkedIn:** `https://www.linkedin.com/in/lemonc00l/`

---

## 1. English CV Version (ATS-Optimized)

### 1.1. Standard Version (4–5 Bullet Points — Recommended for 1-Page CV)

**SAP-to-Vietnam Traceability Bridge — Clean Core Enterprise PoC (SAP S/4HANA MM/PP/QM/SD & MDG)**  
*Role: Solution Architect & Functional Consultant (Self-Directed Capstone) | GitHub: github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge | Live Demo: https://sap-to-vietnam-traceability-bridge.onrender.com*

- **Functional Architecture & Clean Core WRICEF Specification:** Architected a side-by-side **Clean Core** traceability bridge aligning **SAP S/4HANA (MM/PP/QM/SD/LE-HU)** Batch Management (`MARA`, `MARM`, `MEAN`, `MCH1`, `AUSP`, `MATDOC`, `VEKP`) and standard OData APIs with Vietnam's **Law 78/2025/QH15**, **Decree 37/2026/ND-CP** (Art. 23, 52, 53), **Decree 372/2026/ND-CP**, and **TCVN 12850/13274/13275** — resolving 5 ERP-to-National traceability gaps without modifying ERP core tables.
- **Master Data Governance (MDG) & Automated Data Quality Gate:** Designed a 4-schema **PostgreSQL** architecture (23 tables, 13 FKs, 30 CHECKs) and a **10-rule Data Quality Gate (`DQ-01..DQ-10`)** validating **GS1 (`GTIN-14`, `GLN-13`, `SSCC-18`, Mod-10, AI 10)** and operational logic; blocked **16/16 isolated faults (0 False Positives)** into quarantine (`dq_exceptions`) while preserving 100% clean Canonical data.
- **N–N Batch Genealogy & 2-Stage Mass Balance Reconciliation:** Engineered a **PostgreSQL `WITH RECURSIVE`** traceability engine consolidating 5 EPCIS 2.0 CTEs across **Split (`1→N`)** and **Merge (`N→1`)** production orders (including physical scrap `Mvt 551` and ~80% moisture evaporation), achieving **`0.00%` (`0.000 KG`) Mass Balance variance** across `3,600 KG` raw input and `430 KG` finished goods.
- **Resilient Integration, Privacy-by-Design & Mock Recall Automation:** Built an OpenAPI 3.0.3 **FastAPI** Mock National Platform (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) and adapter mirroring **SAP BTP Integration Suite** (`HTTP 409` Idempotency, `HTTP 503` exponential-backoff Retry Queue/DLQ with `33/33` recovery, Pydantic `extra="forbid"` blocking `100%` commercial/B2B leaks); executed an end-to-end **Mock Recall Drill (`MRD-2026-001`) in `0.90s`** (vs. `< 5 min` SLA) with live `RECALLED` E-Label synchronization and **`18/18` passing `pytest` E2E tests**.
- **Executive Analytics & Recall Simulation:** Delivered a **4-page Power BI Star Schema dashboard** (14 BI views, 12 single-direction `1:*` relationships, anti-double-counting DAX) enabling instant MDG health monitoring, Mass Balance auditing, interactive batch recall scoping (`70 KG` SL02 quarantine vs. `50 KG` customer recall), and API resilience tracking.

---

### 1.2. Compact Version (3 Bullet Points — When Space Is Tight)

**SAP-to-Vietnam Traceability Bridge — Clean Core PoC (SAP MM/PP/QM/SD, MDG & Integration)**
- **Clean Core & WRICEF Design:** Designed a side-by-side **SAP S/4HANA** traceability & **MDG** solution mapping `MARA/MEAN/MCH1/MATDOC/VEKP` to **GS1 (`GTIN-14`, `GLN-13`, `SSCC-18`)** and **5 EPCIS CTEs** compliant with Vietnam **Decree 37/372/2026** and **TCVN 12850**, eliminating core ERP customization.
- **Data Governance & N–N Genealogy:** Built a 4-schema **PostgreSQL** engine (`WITH RECURSIVE`) with a **10-rule DQ Gate** (`16/16` faults quarantined, `0` false positives) and 2-stage **Mass Balance (`0.00%` variance)** across Split (`1→N`) and Merge (`N→1`) batches, verified by **`18/18` automated `pytest` cases**.
- **Resilient Integration & Power BI Recall Simulator:** Implemented **FastAPI** mock national APIs (`409` Idempotency, `503` Retry Queue/DLQ, `0` commercial data leaks) and a **4-page Power BI Star Schema dashboard**, cutting Mock Recall scoping time to **`0.90s`** (vs. `< 5 min` SLA).

---

## 2. Vietnamese CV Version (Tư vấn Nghiệp vụ SAP Functional & MDG)

**SAP-to-Vietnam Traceability Bridge — Kiến trúc Clean Core tích hợp SAP S/4HANA & Cổng Truy xuất Nguồn gốc Quốc gia**  
*Vai trò: Solution Architect & SAP Functional Analyst (Dự án cá nhân chuyên sâu) | GitHub: github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge | Live Demo: https://sap-to-vietnam-traceability-bridge.onrender.com*

- **Thiết kế Nghiệp vụ & Đặc tả Interface WRICEF (Clean Core):** Phân tích quy trình End-to-End (BPMN 2.0 — 6 Swimlanes) cho doanh nghiệp chế biến nông sản trên **SAP S/4HANA (`MM/PP/QM/SD/LE-HU`)**, đối chiếu trực tiếp chuẩn SAP OData API (`API_PRODUCT_SRV`, `API_BATCH_SRV`, `API_MATERIAL_DOCUMENT_SRV`) với **Luật 78/2025/QH15**, **Nghị định 37/2026/NĐ-CP** (Điều 23, 52, 53), **Nghị định 372/2026/NĐ-CP** và **TCVN 12850/13274/13275** nhằm giải quyết trọn vẹn 5 khoảng trống truy xuất mà không chỉnh sửa lõi ERP.
- **Quản trị Dữ liệu chủ (SAP MDG) & Cổng Kiểm định Chất lượng (DQ Gate):** Thiết kế mô hình dữ liệu 4 schema **PostgreSQL** (23 bảng, 13 Physical FKs, 30 CHECKs), ánh xạ chuẩn **GS1 (`GTIN-14`, `GLN-13`, `SSCC-18`, Mod-10, AI 10)** và xây dựng **10 quy tắc DQ (`DQ-01..DQ-10`)** cùng ma trận phân quyền RACI 5×10; chặn tự động **16/16 ca lỗi cô lập (0 báo nhầm)** vào bảng cách ly `dq_exceptions`, bảo vệ 100% tầng dữ liệu sạch.
- **Động cơ Phả hệ Lô N–N & Đối soát Mass Balance 2 Chặng:** Thiết kế bộ ánh xạ **5 sự kiện CTE / 5W KDE** và truy vấn đệ quy **`WITH RECURSIVE`** xử lý đồng thời **Tách lô (`1→N`)** và **Gộp lô (`N→1`)** trong kịch bản hao hụt kép (phế phẩm `Mvt 551` + bay hơi ẩm sấy lạnh ~80%), đạt **sai lệch Mass Balance `0.000 KG` (`0.00%`)** trên cả chặng sản xuất (`3,600 KG`) và thành phẩm (`430 KG`).
- **Tích hợp Chịu lỗi (SAP BTP Pattern), Bảo mật & Diễn tập Thu hồi:** Xây dựng đặc tả **OpenAPI 3.0.3** và lớp Adapter mô phỏng **SAP BTP Integration Suite** (chống trùng lặp `HTTP 409`, hàng đợi `Retry Queue`/`DLQ` phục hồi `33/33` lỗi `HTTP 503`, phân tách bảo mật 7 trường Public vs 9 trường Cơ quan quản lý với `0` rò rỉ giá vốn/hợp đồng); hoàn tất **Diễn tập thu hồi giả định `MRD-2026-001` trong `0.90 giây`** (SLA `< 5 phút`) với **18/18 ca kiểm thử `pytest` đạt PASS**.
- **Phân tích Quản trị trên Power BI Star Schema:** Xây dựng **Dashboard Power BI 4 trang** (14 Star Schema Views, 12 quan hệ `1:*` một chiều, DAX chống cộng dồn trùng `SUMX(VALUES(...))`) phục vụ giám sát DQ Score, đối soát Mass Balance, mô phỏng thu hồi tức thì theo mã vùng trồng (`Z_PUC_CODE`) và giám sát đồng bộ API.

---

### 2.1. Optional `v1.1.0` Extension Bullet (Clean Core Web Drop Zone & Read-Only AI Copilot — SAP Joule Pattern)
*(Tùy chọn thêm vào CV khi ứng tuyển các team **SAP BTP**, **Digital Supply Chain** hoặc **AI-enabled ERP**):*

- **EN:** **Clean Core Web Portal, Public E-Label QR & Read-Only AI Copilot (SAP Joule Pattern):** Extended the platform (`v1.1.0`) with an **SAP AL11/BTP-style CSV Drop Zone (`/portal`)**, a no-login mobile-first **Public E-Label QR UI (`/e-label`)** enforcing live `RECALLED` alerts, and a **Read-Only AI Traceability Copilot** (`PostgreSQL readonly=True`, 2-layer privacy/write guardrails, SAP T-Code remediation guidance) verified by **`30/30` passing `pytest`** E2E tests (`18` core + `12` web/AI).
- **VI:** **Cổng Web Clean Core, Nhãn điện tử QR & Trợ lý AI Chỉ-Đọc (Mẫu SAP Joule):** Mở rộng hệ thống (`v1.1.0`) với **SAP CSV Extract Drop Zone (`/portal`)** chống Shadow IT, trang **Nhãn điện tử QR công khai (`/e-label`)** bật cảnh báo đỏ `RECALLED` tức thời, và **AI Traceability Copilot chỉ-đọc** khóa cứng `readonly=True` ở tầng PostgreSQL (hướng dẫn sửa lỗi theo T-Code SAP `MM02`/`MSC2N`/`MIGO`/`CO02`, 2 lớp chặn giá thương mại & lệnh ghi DB), đạt **`30/30` ca kiểm thử tự động `pytest` PASS**.

---

## 3. LinkedIn Kit (Project Description & Announcement Post)

### 3.1. LinkedIn "Projects" Section Description
> **Title:** SAP-to-Vietnam Traceability Bridge — Clean Core PoC (SAP S/4HANA MM/PP/QM/SD, MDG & National E-Label)  
> **URL:** `https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge`  
> **Description:**  
> Designed and verified an end-to-end **Clean Core** Proof of Concept bridging **SAP S/4HANA** Batch Management (`MARA`, `MEAN`, `MCH1`, `AUSP`, `MATDOC`, `VEKP`) with Vietnam's **Decree 37/2026/ND-CP**, **Decree 372/2026/ND-CP**, and **TCVN 12850** traceability & electronic labeling framework.
>
> Key highlights:
> - **MDG & Data Quality Gate:** 4-schema PostgreSQL architecture (23 tables + 14 BI Star Schema views), GS1 Mod-10 (`GTIN-14`/`GLN-13`/`SSCC-18`), and 10 automated DQ rules blocking `16/16` dirty ERP records (`0` false positives).
> - **N–N Batch Genealogy & Mass Balance:** `WITH RECURSIVE` SQL engine handling Split (`1→N`) & Merge (`N→1`) batches with **`0.000 KG` (`0.00%`)** 2-stage Mass Balance variance.
> - **Resilient Integration & Privacy-by-Design:** OpenAPI 3.0.3 FastAPI mock national platform (`VNPC`, `NATIONAL_TXNG`, `E_LABEL`) with `HTTP 409` Idempotency, `HTTP 503` Retry Queue/DLQ (`33/33` recovered), and strict Pydantic Whitelist (`0` commercial/B2B leaks).
> - **Mock Recall & BI:** 4-page Power BI Executive Dashboard + Mock Recall Drill (`MRD-2026-001`) completed in **`0.90s`** (vs. `< 5 min` SLA), backed by **`18/18` passing `pytest`** E2E tests.

---

### 3.2. LinkedIn Announcement Post Template (Đăng chia sẻ cộng đồng SAP Việt Nam)

```text
🚀 Chia sẻ dự án cá nhân mới nhất của mình: SAP-to-Vietnam Traceability Bridge (Clean Core PoC)!

Trong quá trình tìm hiểu định hướng SAP Functional Consultant (MM/SCM) & Master Data Governance (MDG), mình đặt ra một bài toán rất thực tế cho doanh nghiệp chế biến nông sản tại Việt Nam:
👉 Doanh nghiệp đã vận hành SAP S/4HANA (MM/PP/QM/SD/LE-HU) rất chặt chẽ về hạch toán lô (Batch Management), nhưng làm thế nào để đáp ứng trọn vẹn Luật 78/2025/QH15, Nghị định 37/2026/NĐ-CP (Nhãn điện tử, lưu trữ >= 12 tháng sau HSD), Nghị định 372/2026/NĐ-CP (UID GS1 Digital Link từ 01/01/2027) và TCVN 12850 mà KHÔNG phải tùy biến xâm lấn lõi ERP (Clean Core)?

Mình đã tự thiết kế và kiểm chứng toàn trình một kiến trúc Clean Core Side-by-Side gồm 4 khối (mô phỏng 1:1 tư duy SAP MDG, SAP GBT, SAP BTP Integration Suite & SAC):
✅ Khối 1 & 2 (MDG & DQ Gate): Chuẩn hóa SAP MATNR/CHARG/VEKP sang GS1 (GTIN-14, GLN-13, SSCC-18 Mod-10) và cổng kiểm định 10 quy tắc DQ-01..DQ-10 — chặn 16/16 bản ghi lỗi (0 báo nhầm) trước khi vào Clean Core.
✅ Khối 3 (Genealogy & Mass Balance): Đồ thị phả hệ lô N–N (PostgreSQL WITH RECURSIVE) xử lý cả Tách lô (1→N) lẫn Gộp lô (N→1) trong bài toán sấy lạnh hao hụt ẩm ~80%, đạt sai lệch Mass Balance = 0.000 KG (0.00%).
✅ Khối 4 (Resilient Integration & BI): OpenAPI 3.0.3 / FastAPI giả lập VNPC, Cổng TXNG & Nhãn điện tử công khai (tách bạch 7 trường Public vs 9 trường Cơ quan quản lý, 0 rò rỉ giá vốn/hợp đồng), kiểm chứng chịu lỗi HTTP 409 Idempotency & HTTP 503 Retry Queue (phục hồi 33/33) cùng Dashboard Power BI 4 trang (Star Schema).
✅ Kiểm chứng thực tế: Hoàn tất Diễn tập Thu hồi giả định (Mock Recall Drill) trong 0.90 giây (so với SLA < 5 phút) và 18/18 bài kiểm thử tự động pytest đạt PASS.

Mình công khai toàn bộ tài liệu nghiệp vụ (BPMN 2.0, ERD, SAP OData Alignment, DQ Rules, RACI, OpenAPI Contract), mã nguồn và file Power BI (.pbix) dưới giấy phép MIT để lưu trữ Portfolio và rất mong nhận được góp ý từ các anh/chị đi trước trong cộng đồng SAP Việt Nam!

🔗 Public GitHub Repository: https://github.com/minhllk24/SAP-to-Vietnam-Traceability-Bridge

#SAP #SAPS4HANA #CleanCore #SAPMM #SAPMDG #SAPBTP #SupplyChainTraceability #GS1 #PowerBI #VietnamDecree37 #Portfolio
```

---

## 4. 30-Second Elevator Pitch (Mở màn Phỏng vấn với Lead SAP Consultant)

> *"Chào anh/chị, dự án tâm đắc nhất của em là **SAP-to-Vietnam Traceability Bridge** — một bản PoC kiến trúc **Clean Core** giải quyết bài toán doanh nghiệp chế biến nông sản chạy **SAP S/4HANA** cần tuân thủ **Nghị định 37 và 372/2026** về truy xuất nguồn gốc, nhãn điện tử và mã UID quốc gia. Thay vì sửa code vào lõi ERP, em đóng vai trò phân tích nghiệp vụ và viết **WRICEF Functional Specification** cho một lớp cầu nối Side-by-Side gồm 4 khối: cổng **MDG Data Quality Gate** chặn 10 nhóm lỗi dữ liệu chủ GS1 (`GTIN/GLN/SSCC`) và chứng từ SAP trước khi đi tiếp; bộ dựng **phả hệ lô N–N (`WITH RECURSIVE`)** cân đối **Mass Balance sai lệch `0.00%`** cho cả tách lô lẫn gộp lô; lớp tích hợp chịu lỗi tương đương **SAP BTP Integration Suite** (`HTTP 409` chống trùng, `HTTP 503` Retry Queue, tách bạch 7 trường công khai không lộ giá vốn); và **Dashboard Power BI 4 trang** cho phép diễn tập thu hồi trong chưa tới 1 giây. Vì là dự án cá nhân không có license SAP Cloud, em dùng PostgreSQL, FastAPI và Power BI để mô phỏng sát chuẩn **SAP OData API, SAP GBT và SAP BTP** ở chi phí 0 đồng và khóa kiểm chứng bằng 18/18 test tự động."*

*(Độ dài thực tế: ~38–42 giây khi nói tốc độ vừa phải — mở đầu thẳng bằng **bài toán SAP & Clean Core**, chốt gọn bằng **con số kiểm chứng thực tế** và giải thích rõ **vì sao chọn stack PoC 0 VNĐ**.)*
