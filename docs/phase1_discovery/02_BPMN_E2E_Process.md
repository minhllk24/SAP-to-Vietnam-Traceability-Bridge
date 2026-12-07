# QUY TRÌNH END-TO-END CHẾ BIẾN THANH LONG SẤY (BPMN 2.0)

**Mã tài liệu:** `DOC-P1-02`  
**Phiên bản:** 1.0 (Chốt phương án 1A – 2A – 3A theo Tổ hợp Thuận Mỹ, Tây Ninh (Long An cũ))  
**Giai đoạn:** Phase 1 — Discovery & Business Analysis  
**Sơ đồ Draw.io đi kèm:** [`docs/assets/BPMN_E2E_Process.drawio`](../assets/BPMN_E2E_Process.drawio)

---

## 0. Quy ước nghiệp vụ & Cơ cấu tổ chức SAP (Baseline)

Để đảm bảo nhất quán tuyệt đối giữa lõi **SAP S/4HANA**, mô hình dữ liệu chuẩn hóa (**Canonical Model**) và chuẩn **GS1 / TCVN 12850**, quy trình End-to-End được chốt theo cấu trúc sau:

- **Cơ cấu tổ chức SAP (`Plant` / `Storage Location` ↔ `GLN`):**
  - **Plant `VN01`:** Tổ hợp Chế biến Thanh long Long Châu — xã Thuận Mỹ, tỉnh Tây Ninh (Long An cũ) *(1 GLN cấp Plant)*.
  - **Storage Location `SL01`:** Cụm Tiếp nhận, Sơ chế & Kho mát Thuận Mỹ *(GLN riêng — tiếp nhận, kiểm tra nhanh, lưu kho mát nguyên liệu tươi)*.
  - **Storage Location `SL02`:** Khu Chế biến sâu & Kho thành phẩm HACCP Thuận Mỹ *(GLN riêng — dây chuyền sấy lạnh, đóng gói, lưu kho và xuất bán thành phẩm)*.
- **Phân định cấp độ mã định danh (SAP Master Data vs. Handling Unit):**
  - **`GTIN-13`** (Gói 250g, Gói 500g) và **`GTIN-14`** (Thùng 20 gói): Thuộc cấp **Material / Packaging Master** (`MARA` / `MARM` / `MEAN-EAN11`).
  - **`SSCC`** (*Serial Shipping Container Code* — 18 chữ số): Thuộc cấp **Handling Unit (`VEKP-EXIDV` / `VEPO`)** ở tầng giao dịch; được sinh động cho từng pa-lét cụ thể tại công đoạn đóng gói/xếp pa-lét ở `SL02`, **không** phải mã SKU tĩnh trong Material Master.
- **Phạm vi Batch Genealogy & Mass Balance:**
  - Theo dõi phả hệ lô và cân đối khối lượng chặt chẽ trên **2 nguyên liệu chính**: Thanh long tươi ruột đỏ & Thanh long tươi ruột trắng (`ROH`, Batch-managed).
  - Dung dịch ngâm chống oxy hóa ($K_2S_2O_5$ 3g/l + Vitamin C 0.15%) và túi nhôm hút chân không được quản lý dạng **Bulk / Non-batch material**, ghi nhận ở mức thông số công nghệ trong Routing, không tạo Raw Batch trong đồ thị phả hệ MVP.
  - **1 Production Order (`CO01`/`AFKO`) duy nhất** bao trọn Routing 11 công đoạn chế biến thanh long sấy, ghi nhận đồng thời **2 loại hao hụt**: (i) Phế phẩm vật lý (quả dập, vỏ gọt bỏ → `Movement Type 551`) và (ii) Hao hụt bay hơi ẩm khi sấy lạnh (*Process Loss / Moisture Evaporation*).

---

## 1. Phân vai (6 Swimlanes) trong quy trình End-to-End

| Swimlane | Tên đơn vị / Hệ thống | Vai trò chính & Chứng từ / Mã định danh sở hữu |
| :---: | :--- | :--- |
| **Lane 1** | **Nhà cung cấp / Nông trại** *(Supplier — GLN)* | Các nhà vườn thanh long tại vùng Tây Ninh (Châu Thành, Long An cũ) đạt chuẩn **VietGAP / GlobalGAP**, sở hữu **Mã số vùng trồng (`Z_PUC_CODE`)** và mã định danh địa điểm **GLN**; thu hoạch và giao thanh long tươi kèm phiếu giao hàng/lô nhà cung cấp (`BatchBySupplier`). |
| **Lane 2** | **Mua hàng & Kho vận — SAP MM/WM** | Vận hành luồng P2P & Logistics trong Plant `VN01`: lập PO (`ME21N`/`EKKO`), nhập kho nguyên liệu vào `SL01` (`MIGO` Mvt `101`), chuyển kho nội bộ `SL01` → `SL02` (`MIGO` Mvt `311`), đóng thùng (`GTIN-14`) & xếp Pa-lét sinh Handling Unit `SSCC` (`VEKP-EXIDV`) tại `SL02`, lập Outbound Delivery (`VL01N`/`LIKP`) và xuất giao khách (`VL02N` Mvt `601`). |
| **Lane 3** | **Kiểm soát chất lượng — SAP QM** | Thực hiện kiểm định đầu vào tại `SL01` (độ chín, Brix, dư lượng, đối chiếu `Z_PUC_CODE` & `Z_CERT_STD`) và kiểm định thành phẩm tại `SL02` (độ ẩm sau sấy `Z_MOISTURE_PCT` < 15%, an toàn thực phẩm) qua `QA32`; cập nhật Batch Status (`Unrestricted`/`Blocked`) và Batch Classification (`AUSP`: NSX, HSD, PUC, VietGAP/GlobalGAP, độ ẩm). |
| **Lane 4** | **Sản xuất chế biến — SAP PP** | Mở Lệnh sản xuất (`CO01`/`AFKO`), xuất tiêu hao nguyên liệu tươi tại `SL02` (`MIGO` Mvt `261`), thực thi **Routing 11 công đoạn chế biến thanh long sấy** (Rửa → Phân loại → Bóc vỏ → Cắt lát 5–7 mm → Chần → Ngâm $K_2S_2O_5$/Vitamin C → Để ráo → Sấy lạnh Heat Pump 50–70°C, 10–15h → Đóng túi nhôm hút chân không → Dán nhãn & kiểm tra mã QR bằng camera AI), ghi nhận phế phẩm (`Mvt 551`) + hao hụt ẩm (*Process Loss*) và nhập kho thành phẩm vào `SL02` (`MIGO` Mvt `101`, hỗ trợ **Tách lô** & **Gộp lô**). |
| **Lane 5** | **SAP-to-Vietnam Traceability Bridge** *(Clean Core Layer)* | Lớp tích hợp Side-by-Side độc lập: đồng bộ Staging Tables (PostgreSQL) → **Data Quality Gate** (chặn 100% lỗi vào `dq_exceptions`, báo Data Steward) → **Event Mapper** (gom chứng từ thành 5 loại CTE/KDE + dựng đồ thị phả hệ N–N `WITH RECURSIVE` & Mass Balance) → **Integration Adapter** (sinh `Idempotency Key`, xử lý `HTTP 409`/`503` + `Retry Queue`, ghi `Audit Log`) → **Mock Recall Trigger** (kích hoạt cảnh báo thu hồi). |
| **Lane 6** | **Hệ sinh thái TXNG Quốc gia & Khách hàng** | Gồm 4 tác nhân đích: (1) **VNPC** (`vnpc.gs1.gov.vn` — khai báo tiền tố 893 & 7 trường công khai), (2) **Cổng TXNG Quốc gia** (tiếp nhận CTE/KDE & cấp mã **UID GS1 Digital Link** từ 01/01/2027), (3) **Nhãn điện tử NĐ 372** (hiển thị 7 trường công khai & nhận **Recall Alert** theo Điều 52–53 NĐ 37), và (4) **Khách hàng / Nhà phân phối** (định danh **GLN**, tiếp nhận lô hàng vật lý gắn `SSCC`). |

---

## 2. Sơ đồ quy trình End-to-End (Mermaid BPMN-Style Flowchart)

```mermaid
flowchart LR
    %% Styling classes
    classDef sapTask fill:#FFFFFF,stroke:#1B365D,stroke-width:1.5px,color:#1A1A1A
    classDef govGate fill:#FFF8E7,stroke:#D9A441,stroke-width:2px,color:#1B365D,font-weight:bold
    classDef dbStore fill:#F4F6F9,stroke:#1B365D,stroke-width:1.5px,color:#1B365D
    classDef extNode fill:#F8FAFC,stroke:#334155,stroke-width:1.5px,color:#0F172A
    classDef alertNode fill:#FEF2F2,stroke:#B91C1C,stroke-width:2px,color:#7F1D1D

    subgraph L1["Lane 1: Nhà cung cấp / Nông trại (Supplier - GLN)"]
        direction LR
        S0((Start)) --> T1_1["Thu hoạch & Giao thanh long tươi<br/>(VietGAP/GlobalGAP, Mã vùng trồng PUC)"]:::extNode
    end

    subgraph L2["Lane 2: Mua hàng & Kho vận - SAP MM/WM (Plant VN01)"]
        direction LR
        T2_1["1. Tạo PO mua NL<br/>ME21N / EKKO"]:::sapTask
        T2_2["2. Nhập kho NL vào SL01<br/>MIGO Mvt 101 / MATDOC<br/>Tạo Raw Batch (MCH1)"]:::sapTask
        T2_3["4. Chuyển NL đạt chuẩn<br/>SL01 -> SL02<br/>MIGO Mvt 311"]:::sapTask
        T2_4["9. Đóng thùng GTIN-14<br/>& Xếp Pa-lét sinh SSCC<br/>(Handling Unit VEKP-EXIDV) tại SL02"]:::sapTask
        T2_5["10. Tạo Outbound Delivery<br/>VL01N / LIKP & Xuất giao<br/>VL02N Mvt 601 từ SL02"]:::sapTask
    end

    subgraph L3["Lane 3: Kiểm soát chất lượng - SAP QM"]
        direction LR
        T3_1["3. Kiểm định QA đầu vào tại SL01<br/>QA32 / AUSP: PUC, VietGAP,<br/>Brix, Batch Status, NSX/HSD"]:::sapTask
        T3_2["8b. Kiểm định QA thành phẩm SL02<br/>QA32 / AUSP: Độ ẩm < 15%,<br/>Release Batch + NSX/HSD"]:::sapTask
    end

    subgraph L4["Lane 4: Sản xuất chế biến - SAP PP (SL02 - 1 Production Order)"]
        direction LR
        T4_1["5. Mở Lệnh sản xuất<br/>CO01 / AFKO<br/>(1 Order = Routing 11 công đoạn)"]:::sapTask
        T4_2["6. Xuất tiêu hao NL tươi<br/>MIGO Mvt 261 tại SL02<br/>(Hỗ trợ Gộp lô N-1)"]:::sapTask
        T4_3["7. Thực thi 11 Operations chế biến:<br/>Rửa -> Phân loại -> Bóc vỏ -> Cắt 5-7mm -> Chần<br/>-> Ngâm K2S2O5/VitC -> Để ráo -> Sấy lạnh 50-70°C<br/>(10-15h, ẩm <15%) -> Túi nhôm -> Dán nhãn QR AI"]:::sapTask
        T4_4["7b. Ghi nhận Hao hụt:<br/>- Phế phẩm vỏ/quả dập: Mvt 551<br/>- Bay hơi ẩm: Process Loss"]:::sapTask
        T4_5["8. Nhập kho Thành phẩm vào SL02<br/>MIGO Mvt 101 / MATDOC<br/>Tạo Finished Batch (Tách lô 1-N / Gộp lô)"]:::sapTask
    end

    subgraph L5["Lane 5: SAP-to-Vietnam Traceability Bridge (Clean Core Layer)"]
        direction LR
        D5_1[("PostgreSQL Staging<br/>(MARA, MEAN, MCH1,<br/>MATDOC, AFKO, LIKP, VEKP)")]:::dbStore
        G5_1{"DQ Gate Pass?<br/>(8-10 Rules: GTIN Mod-10,<br/>GLN, AI 10, QA Date, Qty>0)"}:::govGate
        D5_2[("dq_exceptions<br/>+ Cảnh báo Data Steward")]:::alertNode
        T5_1["Event Mapper & Genealogy Engine<br/>- Chuyển đổi 5 loại CTE/KDE<br/>- Phả hệ N-N (WITH RECURSIVE)<br/>- Kiểm toán Mass Balance = 0%"]:::sapTask
        D5_3[("Canonical Traceability DB<br/>(Tách dữ liệu Công khai vs Nhạy cảm)")]:::dbStore
        T5_2["Integration Adapter Client<br/>Sinh Idempotency Key & Đẩy API"]:::sapTask
        G5_2{"HTTP Status?"}:::govGate
        T5_3["Retry Queue<br/>(Auto-retry khi dịch vụ phục hồi)"]:::govGate
        T5_4["Idempotency Skip<br/>(Chặn trùng sự kiện)"]:::govGate
        D5_4[("integration_audit_log<br/>(Lưu vết >= 12 tháng sau HSD)")]:::dbStore
        T5_5["Mock Recall Trigger<br/>Truy ngược/xuôi & Phát cảnh báo thu hồi"]:::alertNode
    end

    subgraph L6["Lane 6: Hệ sinh thái TXNG Quốc gia & Khách hàng"]
        direction LR
        T6_1["VNPC (vnpc.gs1.gov.vn)<br/>Khai báo tiền tố 893 & 7 trường công khai"]:::extNode
        T6_2["Cổng TXNG Quốc gia<br/>Nhận CTE/KDE -> Cấp UID<br/>(GS1 Digital Link từ 01/01/2027)"]:::extNode
        T6_3["Nhãn điện tử (NĐ 372)<br/>Hiển thị 7 trường công khai<br/>& Nhận Recall Alert (Điều 52-53 NĐ 37)"]:::extNode
        T6_4["Khách hàng / Nhà phân phối<br/>(GLN) Nhận hàng kèm SSCC"]:::extNode
        E0(((End)))
    end

    %% Core ERP & Physical Flow
    T2_1 -.->|"Gửi PO"| T1_1
    T1_1 -->|"Giao thanh long tươi"| T2_2
    T2_2 --> T3_1
    T3_1 -->|"Đạt QA"| T2_3
    T2_3 --> T4_1
    T4_1 --> T4_2
    T4_2 --> T4_3
    T4_3 --> T4_4
    T4_3 --> T4_5
    T4_4 -.->|"Cân đối Mass Balance"| T4_5
    T4_5 --> T3_2
    T3_2 -->|"Release FG Batch"| T2_4
    T2_4 --> T2_5
    T2_5 -->|"Vận chuyển + SSCC"| T6_4
    T6_4 --> E0

    %% ERP to Traceability Bridge (Clean Core Sync)
    T2_2 -.->|"OData / Staging Sync"| D5_1
    T3_1 -.->|"Batch Classification"| D5_1
    T2_3 -.->|"Mvt 311"| D5_1
    T4_2 -.->|"Mvt 261"| D5_1
    T4_4 -.->|"Mvt 551"| D5_1
    T4_5 -.->|"Mvt 101"| D5_1
    T2_4 -.->|"HU SSCC"| D5_1
    T2_5 -.->|"Mvt 601"| D5_1

    %% Governance & Integration Flow inside Lane 5
    D5_1 --> G5_1
    G5_1 -->|"FAIL"| D5_2
    G5_1 -->|"PASS"| T5_1
    T5_1 --> D5_3
    D5_3 --> T5_2
    T5_2 --> G5_2
    G5_2 -->|"200 / 201 OK"| D5_4
    G5_2 -->|"503 Service Unavailable"| T5_3
    T5_3 -.->|"Retry"| T5_2
    G5_2 -->|"409 Conflict"| T5_4
    T5_4 --> D5_4

    %% Bridge to National Ecosystem
    T5_2 -.->|"Payload 7 trường"| T6_1
    T5_2 -.->|"Payload CTE/KDE"| T6_2
    T6_2 -.->|"Trả mã UID"| D5_4
    T6_2 --> T6_3
    D5_3 -->|"Sự cố chất lượng"| T5_5
    T5_5 -.->|"POST /recall-alert"| T6_3
    T6_3 --> E0
```

---

## 3. Bảng ánh xạ điểm phát sinh chứng từ SAP ↔ Sự kiện CTE (Process-to-SAP-to-CTE Mapping)

| Bước quy trình | Lane chịu trách nhiệm | Nghiệp vụ / T-Code SAP | Bảng SAP nguồn | Movement Type | Sự kiện CTE tương ứng (TCVN 12850) | Điểm kiểm soát trọng yếu (DQ / Mass Balance) |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| **Bước 1: Đặt mua nguyên liệu** | Lane 2 (MM) ↔ Lane 1 (NCC) | Tạo đơn đặt hàng thanh long tươi (`ME21N`) | `EKKO`, `EKPO`, `LFA1` | *(Không phát sinh)* | *(Chứng từ thương mại tham chiếu KDE "Why")* | Kiểm tra Nhà cung cấp có `GLN` hợp lệ trong bảng Cross-Reference. |
| **Bước 2: Nhập kho nguyên liệu tươi tại `SL01`** | Lane 2 (MM/WM) | Goods Receipt against PO (`MIGO`) tại Cụm Thuận Mỹ `SL01`, tạo Raw Batch | `MATDOC`, `MCH1`, `EKKO`, `T001L` | **`101`** | **1. Receiving** *(Tiếp nhận nguyên liệu)* | Chặn nếu thiếu `GLN` của NCC/`SL01`, số lượng ≤ 0, hoặc mã lô (`CHARG`) > 20 ký tự / chứa ký tự đặc biệt (vi phạm GS1 AI 10). |
| **Bước 3: Kiểm định chất lượng đầu vào tại `SL01`** | Lane 3 (QM) | Kiểm tra cảm quan, Brix, chứng nhận & duyệt Usage Decision (`QA32`) | `MCH1`, `MCHA`, `AUSP` *(Characteristics)* | *(Không phát sinh)* | **2. QA / Observation** *(Ghi nhận trạng thái kiểm định)* | Chặn nếu `QA_Date < GR_Date`; bắt buộc có `Z_PUC_CODE` (Mã số vùng trồng), `Z_CERT_STD` (VietGAP/GlobalGAP), NSX & HSD. |
| **Bước 4: Chuyển kho nội bộ `SL01` → `SL02`** | Lane 2 (MM/WM) | Transfer Posting SLoc-to-SLoc (`MIGO`) đưa nguyên liệu đạt chuẩn sang khu chế biến `SL02` | `MATDOC`, `T001L` | **`311`** | **4a. Packing / Aggregation & Internal Transfer** *(Di chuyển giữa 2 GLN nội bộ)* | Đảm bảo chỉ chuyển các Raw Batch có QA Status = `PASSED`; bảo toàn 100% khối lượng nguyên liệu giữa `SL01` và `SL02`. |
| **Bước 5–8: Mở lệnh SX, Xuất NL, Chế biến 11 công đoạn, Hao hụt & Nhập TP tại `SL02`** | Lane 4 (PP) + Lane 3 (QM) | • Mở 1 Lệnh SX (`CO01`) cho Routing 11 công đoạn sấy lạnh<br>• Xuất NL tươi vào lệnh SX (`MIGO`)<br>• Ghi nhận phế phẩm vỏ/quả dập (`MIGO`) & bay hơi ẩm<br>• Nhập kho TP gói 250g/500g (`MIGO`) + QA độ ẩm < 15% (`QA32`) | `AFKO`, `MATDOC`, `MCH1`, `AUSP`, `MARA`, `MEAN` | **`261`** *(GI NL)*<br>**`551`** *(Scrap)*<br>**`101`** *(GR TP)* | **3. Transformation** *(Chế biến / Biến đổi — gom 261 + 101 + 551 theo `AFKO`)* + **2. QA / Observation** *(Độ ẩm thành phẩm `Z_MOISTURE_PCT`)* | • Chặn nếu lệnh SX nhập TP (`101`) nhưng thiếu chứng từ xuất tiêu hao (`261`).<br>• Hỗ trợ quan hệ **N–N** (Tách lô 1→N & Gộp lô N→1).<br>• **Mass Balance:** `Khối lượng NL xuất (261) = Khối lượng TP (101) + Phế phẩm vật lý (551) + Hao hụt bay hơi ẩm (Process Loss)` (sai lệch = 0%).<br>• Kiểm tra `GTIN-13` hợp lệ Mod-10. |
| **Bước 9: Đóng thùng & Xếp Pa-lét tại `SL02`** | Lane 2 (MM/WM) | Đóng gói 20 gói vào thùng carton (`GTIN-14`) và xếp thùng lên Pa-lét sinh Handling Unit (`HU02` / Packing) | `MARM`, `MEAN` *(GTIN-14)*; `VEKP`, `VEPO` *(SSCC)* | *(Handling Unit / Packing)* | **4b. Packing / Aggregation** *(Gộp đơn vị thương mại & logistics: Gói `GTIN-13` → Thùng `GTIN-14` → Pa-lét `SSCC`)* | • Phân tách chặt `GTIN-14` (Master Data) vs `SSCC` (18 chữ số sinh động theo từng Pa-lét).<br>• Chặn nếu 1 `GTIN` gán trùng 2 quy cách đóng gói hoặc sai Mod-10 Check-digit. |
| **Bước 10: Lập lệnh giao hàng & Xuất giao khách từ `SL02`** | Lane 2 (SD/WM) → Lane 6 (KH) | Tạo Outbound Delivery (`VL01N`) & Post Goods Issue (`VL02N`) giao cho Khách hàng/Nhà phân phối | `LIKP`, `LIPS`, `MATDOC`, `KNA1`, `VEKP` | **`601`** | **5. Shipping / Dispatch** *(Giao dịch thương mại / Xuất phân phối)* | • Chặn nếu thiếu `GLN` khách hàng hoặc xuất vượt tồn kho lô.<br>• **Mass Balance đầu ra:** `Sản lượng TP (101) = Tồn kho SL02 + Đã giao (601) + Hủy/Hao hụt TP (551)` (sai lệch = 0%). |
| **Bước 11: Đồng bộ Quốc gia & Thu hồi (Mock Recall)** | Lane 5 (Bridge) → Lane 6 (VNPC / Cổng TXNG / Nhãn ĐT) | Tách payload công khai (7 trường) vs nội bộ (9 trường), đẩy API có `Idempotency Key` & `Retry Queue`; kích hoạt Recall Alert khi có sự cố | `Canonical DB`, `dq_exceptions`, `integration_audit_log` | *(API Integration)* | **Sync CTE/KDE + Recall Alert** *(Điều 23, 52, 53 NĐ 37 & NĐ 372)* | • Chặn gửi trùng (`HTTP 409`), tự động thử lại khi lỗi dịch vụ (`HTTP 503`).<br>• Payload công khai lọc sạch giá mua/bán, thông tin thương mại nhạy cảm; lưu `Audit Log` ≥ 12 tháng sau HSD. |
