# PROJECT CHARTER — SAP-TO-VIETNAM TRACEABILITY BRIDGE

**Phiên bản:** 1.0  
**Giai đoạn:** Phase 1 — Discovery & Business Analysis  
**Trạng thái:** Ready for PM Review  

---

## 1. Thông tin dự án & Định vị chuyên môn

| Hạng mục | Nội dung |
| :--- | :--- |
| **Tên dự án** | **SAP-to-Vietnam Traceability Bridge** (ERP Data Integration & Traceability Management) |
| **Loại hình** | Proof of Concept (PoC) — Enterprise Integration, Master Data Governance (MDG) & Supply Chain Traceability |
| **Ngành hàng & Dữ liệu** | Nhà máy chế biến thanh long sấy tại Việt Nam (*Synthetic Data*, thiết kế theo chuẩn SAP S/4HANA schema) |
| **Định vị chuyên môn** | Giải pháp tư vấn tích hợp ERP–TXNG theo chuẩn **Interface WRICEF** & kiến trúc **Clean Core** (0 VNĐ chi phí bản quyền) |

### Vai trò chuyên môn tích hợp trong phạm vi dự án
1. **SAP Functional Consultant (MM/SCM):** Kiểm soát luồng nghiệp vụ chuẩn từ mua hàng (P2P), nhập kho nguyên liệu, xuất tiêu hao sản xuất, nhập kho thành phẩm đến giao hàng phân phối; nắm vững cấu trúc Material Master, Batch Management, Goods Movement (`Movement Types 101, 261, 311, 551, 601`), Production Order và Outbound Delivery.
2. **Master Data Governance (MDG) Consultant:** Thiết kế Data Dictionary, bảng ánh xạ mã chéo (Cross-Reference) SAP ↔ GS1 (`GTIN`, `GLN`, `SSCC`), quy chế chuẩn hóa dữ liệu chủ và cổng kiểm soát chất lượng dữ liệu (**Data Quality Gates**) ngăn mã rác ngay trước tầng tích hợp.
3. **ERP Integration Architect:** Kiến trúc hóa mô hình dữ liệu trung gian (**Canonical Data Model**), thiết kế hợp đồng giao diện (API Contract), cơ chế chống trùng lặp (**Idempotency**), hàng đợi thử lại (**Retry Queue**) và nhật ký kiểm toán giao dịch (**Audit Log**).
4. **Supply Chain Traceability Specialist:** Chuyển hóa chứng từ hạch toán ERP thành sự kiện truy xuất trọng yếu (**CTE**) kèm đầy đủ phần tử dữ liệu chính (**KDE**) theo chuẩn TCVN & GS1; dựng đồ thị phả hệ lô đa cấp (**Batch Genealogy**) và vận hành diễn tập thu hồi (**Mock Recall**) có cân đối khối lượng (**Mass Balance**).
5. **BI / Data Analytics Consultant:** Mô hình hóa dữ liệu phân tích (Star Schema) trên Power BI nhằm giám sát sức khỏe Master Data, trực quan hóa phả hệ lô, mô phỏng khoanh vùng thu hồi và theo dõi trạng thái đồng bộ kỹ thuật.

---

## 2. Bối cảnh nghiệp vụ & Hành lang pháp lý Việt Nam

Các doanh nghiệp sản xuất – chế biến nông sản thực phẩm tại Việt Nam vận hành trên **SAP S/4HANA ERP** đã có nền tảng quản trị nội bộ chặt chẽ thông qua `Material Master`, `Batch Management`, `Production Order`, `Outbound Delivery` và các chứng từ biến động kho (`Material Document` với `Movement Types 101, 261, 311, 551, 601`). Tuy nhiên, năng lực cốt lõi của ERP vốn phục vụ **hạch toán kế toán vật tư và vận hành nội bộ**, chưa đáp ứng trực tiếp yêu cầu kết nối liên thông với hệ sinh thái truy xuất nguồn gốc quốc gia theo hành lang pháp lý mới:

- **Luật số 78/2025/QH15:** Khung pháp lý cấp luật về chất lượng sản phẩm, hàng hóa, định danh và truy xuất nguồn gốc chuỗi cung ứng.
- **Nghị định 37/2026/NĐ-CP:** Quy định chi tiết về truy xuất nguồn gốc và nhãn điện tử:
  - **Điều 23:** Bắt buộc đảm bảo đầy đủ **9 trường dữ liệu lưu trữ nội bộ** phục vụ quản lý/thanh tra và **7 trường dữ liệu công khai** minh bạch cho người tiêu dùng.
  - **Điều 52 & Điều 53:** Bắt buộc lưu trữ dữ liệu truy xuất **tối thiểu 12 tháng sau hạn sử dụng (HSD)** của sản phẩm và có cơ chế **kích hoạt cảnh báo thu hồi** đồng bộ trực tiếp lên nhãn điện tử khi phát sinh sự cố chất lượng/an toàn thực phẩm.
- **Nghị định 372/2026/NĐ-CP:** Quy định về định danh, truy xuất nguồn gốc, nhãn điện tử và hộ chiếu số sản phẩm; xác lập cơ chế Nền tảng quốc gia **cấp mã định danh duy nhất (UID) theo chuẩn GS1 Digital Link tự động, miễn phí từ ngày 01/01/2027**.
- **Bộ tiêu chuẩn kỹ thuật quốc gia (TCVN):**
  - **TCVN 12850:2019:** Yêu cầu chung đối với hệ thống truy xuất nguồn gốc, cấu trúc sự kiện trọng yếu **CTE** (*Critical Tracking Events*) và phần tử dữ liệu chính **KDE** (*Key Data Elements*).
  - **TCVN 13274:2020:** Hướng dẫn định dạng các loại mã dùng cho truy xuất nguồn gốc theo chuẩn GS1 (`GTIN-13/14`, `GLN`, `SSCC`, Application Identifiers).
  - **TCVN 13275:2020:** Chuẩn định dạng dữ liệu trao đổi phục vụ kết nối, chia sẻ thông tin truy xuất nguồn gốc.

---

## 3. Tuyên bố vấn đề — 5 Khoảng trống kiến trúc (ERP-to-National Traceability Gaps)

Khi kết nối dữ liệu từ lõi SAP S/4HANA ra hệ sinh thái TXNG quốc gia, doanh nghiệp đối mặt với **5 khoảng trống kiến trúc cốt lõi**:

1. **GAP 1 — Data Model Gap (Khoảng trống mô hình mã định danh):**  
   SAP quản lý đối tượng bằng mã nội bộ phục vụ hạch toán (`MATNR`, `WERKS`, `LGORT`, `CHARG`, `LIFNR`, `KUNNR`), trong khi hệ thống TXNG quốc gia yêu cầu mã định danh toàn cầu chuẩn GS1 (`GTIN-13/14`, `GLN`, `SSCC`) theo TCVN 13274:2020. Cần bảng ánh xạ chéo (Cross-Reference) chuẩn hóa và kiểm soát quy tắc định dạng.
2. **GAP 2 — Event Gap (Khoảng trống ngữ nghĩa sự kiện):**  
   SAP ghi nhận biến động vật tư rời rạc theo chứng từ kế toán (`MATDOC` với `Movement Types 101, 261, 311, 551, 601`). Hệ thống TXNG yêu cầu các **Sự kiện trọng yếu (CTE)** có ngữ nghĩa chuỗi cung ứng (Ghi nhận trạng thái, Chế biến/biến đổi, Đóng gói/gộp/tách lô, Giao dịch thương mại) kèm đầy đủ 5 chiều **KDE** (*Ai – Cái gì – Ở đâu – Khi nào – Tại sao*) theo TCVN 12850:2019 và NĐ 372/2026/NĐ-CP.
3. **GAP 3 — Identity & Trust Gap (Khoảng trống phân tầng định danh):**  
   Chưa có cơ chế phân tách và liên kết rõ ràng giữa **3 cấp độ mã**:  
   `Cấp 1: Mã nội bộ ERP (MATNR + CHARG)` → `Cấp 2: Mã doanh nghiệp tự cấp từ tiền tố 893 (đã khai báo trên vnpc.gs1.gov.vn)` → `Cấp 3: Mã UID chuẩn GS1 Digital Link do Nền tảng quốc gia cấp tự động từ 01/01/2027`.
4. **GAP 4 — Integration Gap (Khoảng trống lớp tích hợp & phân tách dữ liệu):**  
   Kết nối điểm–điểm trực tiếp từ ERP ra nhiều cổng đích gây phụ thuộc chặt và rủi ro lộ dữ liệu thương mại. Cần một **Canonical Data Model** độc lập theo nguyên tắc *"nhập một lần tại nguồn, kế thừa cho các hệ thống sau"*, đồng thời tách biệt rạch ròi **payload công khai** (người tiêu dùng) và **payload nghiệp vụ nhạy cảm** (cơ quan quản lý/nội bộ).
5. **GAP 5 — Governance Gap (Khoảng trống quản trị chất lượng & thu hồi):**  
   Thiếu cổng kiểm soát chất lượng dữ liệu (**Data Quality Gates**) để chặn mã thiếu/sai Check-digit trước khi đồng bộ, thiếu ma trận phân quyền **RACI**, thiếu vết kiểm toán (**Audit Trail**) lưu trữ tối thiểu 12 tháng sau HSD và thiếu cơ chế kích hoạt cảnh báo thu hồi đồng bộ lên nhãn điện tử.

---

## 4. Phân định hệ sinh thái SAP & Chiến lược Clean Core (Zero-Cost Alignment)

### 4.1. Phân biệt chức năng SAP Standard và các giải pháp bổ sung

| Cấu phần giải pháp | Bản chất trong hệ sinh thái SAP | Vai trò & Giới hạn thực tế |
| :--- | :--- | :--- |
| **SAP S/4HANA Batch Management** | SAP Standard Core (`MM/PP/SD`) | Quản lý Batch Master (`MCH1`), Classification (NSX/HSD), Material Document (`MATDOC`) và Batch Where-Used List (`MB56`/`CHVW`). Đủ cho truy xuất nội bộ trong 1 hệ thống SAP đơn lẻ, nhưng **không tự sinh chuẩn CTE/KDE** và **không tự kết nối Cổng quốc gia**. |
| **SAP Global Batch Traceability (GBT)** | Sản phẩm riêng biệt (Add-on / License bổ sung) | Chuyên sâu xây dựng mạng lưới **Batch Genealogy** đa cấp xuyên suốt hệ thống SAP và non-SAP, hỗ trợ mạnh cho phân tích thu hồi. Tuy nhiên **chi phí bản quyền cao** và **không có sẵn connector chuẩn** cho Nền tảng TXNG Việt Nam. |
| **SAP Business Network Global Track & Trace** | Cloud Solution (Logistics Visibility) | Tập trung theo dõi các mốc vận chuyển (*Shipment Milestones*) trên chuỗi logistics; **không thay thế** bài toán Batch Genealogy và biến đổi nguyên liệu trong sản xuất. |
| **SAP Integration Suite (SAP BTP)** | Enterprise iPaaS (Cloud Integration & API Management) | Đảm nhận kết nối API, Message Mapping, định tuyến, xử lý lỗi (Retry/DLQ) và giám sát giao dịch. Trong PoC, nguyên lý này được mô phỏng bằng **Python/FastAPI Integration Adapter**. |

### 4.2. Chiến lược Clean Core & Zero-Cost Professional Alignment
- **Side-by-Side Extensibility (Clean Core):** Giữ sạch hoàn toàn lõi ERP (`SAP S/4HANA Core`), không tùy biến xâm lấn (Z-code) vào bảng chuẩn. Toàn bộ logic kiểm soát chất lượng dữ liệu (DQ Gates), chuyển đổi sự kiện (CTE Mapper), phả hệ lô và kết nối Cổng quốc gia được đẩy ra tầng **Integration & Governance Layer** độc lập.
- **Chuẩn hóa theo SAP Business Accelerator Hub (`api.sap.com`):** Thay vì phụ thuộc môi trường SAP Cloud trả phí hoặc bản dùng thử 14 ngày bị khóa API và reset dữ liệu, PoC tham chiếu trực tiếp đặc tả OData API chuẩn miễn phí của SAP gồm:
  - `API_PRODUCT_SRV` (Material Master, Alternate UoM / EAN / GTIN)
  - `API_BATCH_SRV` (Batch Master & Classification)
  - `API_MATERIAL_DOCUMENT_SRV` (Goods Movement / Material Documents)
- **Tương thích thực tế triển khai:** Thiết kế cấu trúc bảng Staging và quy tắc chuyển đổi tương thích 1:1 với các bảng SAP chuẩn và giao diện SAP Fiori, đảm bảo giá trị ứng dụng trực tiếp cho việc viết Functional Specification (FS) và kiểm thử SIT/UAT.

---

## 5. Kiến trúc giải pháp 4 khối chức năng

| Khối chức năng | Công nghệ hiện thực hóa (PoC) | Thành phần SAP tương đương |
| :--- | :--- | :--- |
| **Khối 1: Source ERP Layer** | PostgreSQL 16 Staging Tables mô phỏng cấu trúc bảng chuẩn SAP (`MARA`, `MEAN`, `T001W`, `MCH1`, `EKKO`, `AFKO`, `MATDOC`, `LIKP`) | SAP S/4HANA Core (`MM/PP/SD/QM`) Standard Tables & Transactions |
| **Khối 2: Data Governance & Canonical Model** | PostgreSQL Cross-Reference Tables + Canonical Traceability Schema; Python DQ Validator; bảng `dq_exceptions` ghi nhận lỗi vi phạm | SAP Master Data Governance (`MDG-M` / `MDG-BP`) + SAP Information Steward Data Quality Rules |
| **Khối 3: Traceability & Batch Genealogy Engine** | Python Event Mapper (gom giao dịch SAP thành CTE/KDE); truy vấn đệ quy `WITH RECURSIVE` trên PostgreSQL cho đồ thị phả hệ lô N–N hai chiều; kiểm toán cân đối khối lượng (**Mass Balance**) | SAP Global Batch Traceability (`SAP GBT on S/4HANA`) Network Graph & Where-Used Analysis |
| **Khối 4: Integration Adapter & BI Analytics** | FastAPI Mock Endpoints (VNPC, Cổng TXNG, Nhãn điện tử) tích hợp **Idempotency Key**, **Retry Queue**, **Audit Log** + Power BI Desktop (4 trang phân tích theo Star Schema) | SAP Integration Suite (Cloud Integration + API Management) + SAP Analytics Cloud (`SAC`) / CDS Views |

---

## 6. Phạm vi MVP & Quy mô dữ liệu chuẩn hóa

### 6.1. Phân định phạm vi (Scope Boundary)
- **In-Scope (Bắt buộc trong MVP):**
  - Chuẩn hóa ánh xạ Master Data (`Material` ↔ `GTIN-13/14`, `Plant/Storage/BP` ↔ `GLN`, `Batch` ≤ 20 ký tự theo chuẩn GS1 AI 10).
  - Bộ lọc **8–10 quy tắc Data Quality Gates** tự động chặn dữ liệu vi phạm và đẩy vào `dq_exceptions`.
  - Chuyển đổi **5 loại sự kiện CTE** từ chứng từ Goods Movement SAP (`101`, `261`, `311`, `551`, `601`).
  - Truy vấn phả hệ lô hai chiều (**Backward Tracing** & **Forward Tracking**) hỗ trợ quan hệ **N–N**, tách lô và gộp lô.
  - Tính toán và kiểm chứng **Mass Balance** (Sản xuất = Tồn kho + Đã giao + Hao hụt, sai lệch = 0%).
  - Integration Adapter & Mock API có kiểm soát trùng lặp (**Idempotency**), hàng đợi thử lại (**Retry Queue**) và **Audit Log**.
  - Dashboard **Power BI 4 trang** (DQ & MDG Health, Traceability Overview, Interactive Batch Recall Simulator, Integration Monitoring).
- **Mocked Scope (Mô phỏng có kiểm soát):**
  - Dữ liệu SAP nguồn mô phỏng qua các bảng Staging chuẩn SAP trên PostgreSQL 16.
  - Các endpoint đích (VNPC, Cổng TXNG quốc gia, Nhãn điện tử NĐ 372) giả lập bằng FastAPI, trả về URL mã UID giả lập chuẩn GS1 Digital Link.
  - Giả lập lỗi dịch vụ `HTTP 503` và trùng giao dịch `HTTP 409` để kiểm chứng cơ chế Retry Queue, Idempotency và Audit Log.
- **Out-of-Scope (Để dành cho Phase 2):**
  - Kết nối trực tiếp hệ thống SAP S/4HANA Sandbox/Production live qua RFC/OData thực tế.
  - Cấu hình iFlow vận hành trên SAP BTP Integration Suite bản quyền trả phí.
  - Triển khai Smart Contract hoặc lưu trữ phân tán trên Blockchain thật.

### 6.2. Quy mô tập dữ liệu giả lập chuẩn hóa (Synthetic Dataset Specification)
- **Master Data (Dữ liệu sạch):**
  - **3 Nhà cung cấp** nông sản (mỗi đối tác gán mã `GLN`).
  - **1 Nhà máy chế biến + 2 Kho** nguyên liệu/thành phẩm (gán mã `GLN`).
  - **4 Khách hàng / Nhà phân phối** (gán mã `GLN`).
  - **2 Loại nguyên liệu tươi:** Thanh long ruột đỏ, thanh long ruột trắng.
  - **4 SKU thành phẩm & đơn vị đóng gói:** Gói 250g (`GTIN-13`), Gói 500g (`GTIN-13`), Thùng 20 gói (`GTIN-14`), Pa-lét vận chuyển (`SSCC`).
- **Transactional Data & Kịch bản phả hệ lô:**
  - **5 Lô nguyên liệu đầu vào** (`Raw Batches`).
  - **4 Lệnh sản xuất (`Production Orders`)** tạo ra **6 Lô thành phẩm (`Finished Batches`)**, phủ đầy đủ 4 tình huống thực tế:
    1. **Tách lô (Batch Split):** 1 lô nguyên liệu chế biến thành nhiều lô/quy cách thành phẩm.
    2. **Gộp lô (Batch Merge):** Nhiều lô nguyên liệu phối trộn vào 1 mẻ sấy thành phẩm.
    3. **Hao hụt khối lượng thực tế (Process Loss / Scrap):** Ghi nhận hao hụt sấy và phế phẩm (`Movement Type 551`) đảm bảo cân đối Mass Balance.
    4. **Đóng gói logistics:** Gộp thùng thành phẩm lên Pa-lét mang mã `SSCC` phục vụ giao hàng (`Movement Type 601`).
- **Dữ liệu lỗi cài cắm (Tối thiểu 10 kịch bản vi phạm quản trị):**
  1. Thiếu mã `GTIN` trên SKU thành phẩm.
  2. Sai chữ số kiểm tra (`Mod-10 Check-digit`) của mã GTIN.
  3. 1 mã `GTIN` bị gán trùng cho 2 quy cách đóng gói khác nhau.
  4. Thiếu mã `GLN` của kho/địa điểm phát sinh sự kiện.
  5. Mã lô (`CHARG` / Batch Number) chứa ký tự đặc biệt không hợp lệ theo chuẩn GS1 AI 10.
  6. Ngày kiểm định chất lượng (QA) trước ngày nhập kho nguyên liệu.
  7. Số lượng giao dịch vật tư mang giá trị âm.
  8. Thiếu mã lô tiêu hao (`261`) trong lệnh sản xuất khi nhập kho thành phẩm (`101`).
  9. Trùng `Event ID` / `Idempotency Key` khi đẩy sang API đích (`HTTP 409`).
  10. Endpoint đích gặp sự cố dịch vụ tạm thời (`HTTP 503`) kích hoạt Retry Queue.

---

## 7. Lộ trình 8 Phase & Tiêu chí nghiệm thu tổng thể

### 7.1. Bảng tóm tắt lộ trình triển khai 8 Phase

| Phase | Tên giai đoạn | Đầu ra trọng tâm (Deliverables) | Tiêu chí nghiệm thu giai đoạn |
| :---: | :--- | :--- | :--- |
| **Phase 1** | Discovery & Business Analysis | `01_Project_Charter.md`, BRD, Sơ đồ BPMN 2.0, Ma trận CTE/KDE, Use Cases Matrix | Mỗi bước BPMN gắn đúng chứng từ SAP; Ma trận CTE/KDE phủ đủ 9 trường lưu trữ & 7 trường công khai (Điều 23 NĐ 37). |
| **Phase 2** | Data Architecture & Governance | Data Dictionary, SAP-to-GS1 Mapping Workbook, ERD Diagram, DQ Rules Catalog, RACI Matrix | Mô hình hỗ trợ quan hệ N–N, tách/gộp lô; GTIN lưu chuỗi 14 ký tự; phân tách rõ dữ liệu công khai và nhạy cảm. |
| **Phase 3** | Synthetic ERP Dataset & DB Setup | Bộ CSV `raw_clean/` & `raw_dirty/`, `schema_staging.sql`, `schema_canonical.sql`, `seed_data.py`, Scenario Catalog | 1 lệnh tái tạo toàn bộ CSDL PostgreSQL; dữ liệu sạch cân đối 100% khối lượng; dữ liệu lỗi đủ 10 ca vi phạm. |
| **Phase 4** | Data Governance Gate & Traceability Engine | `dq_validator.py`, `master_mapper.py`, `event_mapper.py`, `genealogy_views.sql` | Tự động chặn 100% bản ghi lỗi cài cắm; truy vấn Backward/Forward trả kết quả chính xác trong 1 truy vấn; sai lệch Mass Balance = 0%. |
| **Phase 5** | Integration Adapter & Mock National Platform | `API_Contract.yaml`, `mock_national_api.py`, `destination_adapter.py`, `Error_Handling_Design.md` | Gửi trùng không sinh sự kiện lặp; lỗi `HTTP 503` tự động vào Retry Queue và đồng bộ lại khi phục hồi; payload công khai lọc sạch trường nhạy cảm. |
| **Phase 6** | BI & Analytics Dashboard | `Traceability_Bridge_Analytics.pbix` (4 trang), Bộ ảnh chụp Dashboard, `KPI_Definitions_DAX.md` | Chọn slicer 1 lô nguyên liệu lỗi tự động khoanh vùng 100% khách hàng và sản phẩm thu hồi; DQ Score phản ánh đúng thực tế. |
| **Phase 7** | End-to-End Testing & Mock Recall Drill | `Test_Cases_Matrix.xlsx`, `tests/test_pipeline.py`, `Mock_Recall_Drill_Report.md`, `Test_Execution_Results.md` | 100% test cases trọng yếu đạt Pass; Biên bản diễn tập chứng minh cân đối đủ 100% khối lượng (Sản xuất = Tồn kho + Đã giao + Hao hụt). |
| **Phase 8** | Portfolio Packaging & Interview Prep | GitHub Repo Public, `README.md` hoàn chỉnh, `Demo_Walkthrough.mp4`, `CV_Project_Bullets.md`, `Interview_Presentation.pptx` | Người đánh giá kỹ thuật clone repo và chạy được toàn bộ demo trong dưới 10 phút; tài liệu nhấn mạnh tư duy SAP Functional & MDG. |

### 7.2. Tiêu chí nghiệm thu tổng thể (Overall Exit Criteria)
1. **Data Governance:** 100% bản ghi lỗi trong tập `raw_dirty/` (tối thiểu 10 kịch bản) bị chặn tự động tại DQ Gate và ghi vết đầy đủ vào `dq_exceptions`, không lọt vào tầng Canonical.
2. **Traceability & Mass Balance:** Truy vấn **Backward Tracing** và **Forward Tracking** (bao gồm tách lô, gộp lô N–N) thực thi chính xác trong **1 câu truy vấn SQL (`WITH RECURSIVE`)**; cân đối khối lượng đạt **sai lệch = 0%**.
3. **Integration & Security:** API công khai lọc sạch 100% dữ liệu thương mại nhạy cảm; cơ chế **Idempotency** chặn trùng lặp tuyệt đối và **Retry Queue** phục hồi thành công các bản ghi lỗi `HTTP 503`.
4. **Reproducibility:** Toàn bộ hệ thống (PostgreSQL Docker + Seed + DQ Gate + Genealogy + Mock API + Pytest) có thể khởi chạy và kiểm chứng trên máy mới trong **dưới 10 phút**.
