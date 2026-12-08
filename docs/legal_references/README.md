# Tài liệu Pháp lý & Tiêu chuẩn Quốc gia Tham khảo (Legal & TCVN References)

Thư mục này lưu trữ bộ văn bản quy phạm pháp luật, Tiêu chuẩn Quốc gia (TCVN) và tài liệu tập huấn chính thức do **Trung tâm Mã số, Mã vạch Quốc gia (GS1 Việt Nam)** phối hợp **Sở Khoa học & Công nghệ tỉnh Tây Ninh** tổ chức năm 2026 — làm căn cứ thiết kế kiến trúc cho dự án **SAP-to-Vietnam Traceability Bridge**.

---

## 1. Văn bản Quy phạm Pháp luật (Legal Decrees)

| Tệp tài liệu | Nội dung chính | Hiệu lực |
|---|---|---|
| [`Decree_37_2026_ND-CP_Product_Quality_Traceability_ELabel_DPP.pdf`](Decree_37_2026_ND-CP_Product_Quality_Traceability_ELabel_DPP.pdf) | **Nghị định 37/2026/NĐ-CP** quy định chi tiết Luật Chất lượng sản phẩm, hàng hóa (Luật 78/2025/QH15): phân loại 3 mức rủi ro (Điều 4–6), MSMV & TXNG (Điều 21–31), Hộ chiếu số sản phẩm — DPP (Điều 32–34), Nhãn hàng hóa & Nhãn điện tử (Chương IV, Điều 52–55). | `23/01/2026` |
| [`Decree_372_2026_ND-CP_National_ID_Auth_Traceability_Platform.pdf`](Decree_372_2026_ND-CP_National_ID_Auth_Traceability_Platform.pdf) | **Nghị định 372/2026/NĐ-CP** quy định về định danh, xác thực và truy xuất nguồn gốc trên Nền tảng quốc gia (Bộ Công an vận hành); cấu trúc mã định danh sản phẩm **UID theo chuẩn GS1 Digital Link** (`https://[DOMAIN]/01/[GTIN]/10/[BATCH]`) và 4 nhóm sự kiện theo dõi (Khoản 3 Điều 11). | `01/01/2027` |

---

## 2. Tiêu chuẩn Quốc gia về Truy xuất Nguồn gốc (TCVN Standards)

| Tệp tài liệu | Nội dung chính | Viện dẫn pháp lý |
|---|---|---|
| [`TCVN_12850_2019_Traceability_System_General_Requirements.pdf`](TCVN_12850_2019_Traceability_System_General_Requirements.pdf) | **TCVN 12850:2019** — Truy xuất nguồn gốc: Yêu cầu chung đối với hệ thống truy xuất nguồn gốc (CTE/KDE 5W, 1 bước trước – 1 bước sau, quản trị chất lượng dữ liệu, diễn tập thu hồi giả định >= 1 lần/năm & cân đối khối lượng). | Điều 23 NĐ 37/2026/NĐ-CP |
| [`TCVN_13274_2020_Traceability_Code_Formatting_Guidelines.pdf`](TCVN_13274_2020_Traceability_Code_Formatting_Guidelines.pdf) | **TCVN 13274:2020** — Truy xuất nguồn gốc: Hướng dẫn định dạng các mã dùng cho truy vết (GTIN-13/14, GLN-13, SSCC-18, AI 10 số lô/mẻ, thuật toán Mod-10, nguyên tắc không tái sử dụng mã). | Điều 23 NĐ 37/2026/NĐ-CP |
| [`TCVN_13275_2020_Traceability_Data_Carrier_Formats.pdf`](TCVN_13275_2020_Traceability_Data_Carrier_Formats.pdf) | **TCVN 13275:2020** — Truy xuất nguồn gốc: Định dạng vật mang dữ liệu (EAN-13, GS1-128, QR Code theo GS1 Digital Link, GS1 DataMatrix, RFID/NFC). | Điều 23 NĐ 37/2026/NĐ-CP |

---

## 3. Tài liệu Tập huấn Chính thức (Sở KH&CN Tây Ninh — 2026)

| Tệp tài liệu | Nội dung chính |
|---|---|
| [`Training_CD1_MSMV_and_Traceability_TayNinh_2026.pptx`](Training_CD1_MSMV_and_Traceability_TayNinh_2026.pptx) | **Chuyên đề 1:** Mã số mã vạch, định danh sản phẩm và truy xuất nguồn gốc theo Luật 78/2025/QH15, NĐ 37/2026/NĐ-CP và NĐ 372/2026/NĐ-CP (9 trường dữ liệu Khoản 5 Điều 23, 7 trường công khai Khoản 7 Điều 23, quy tắc số lô AI 10, diễn tập truy xuất). |
| [`Training_CD2_Traceability_Requirements_TCVN_TayNinh_2026.pptx`](Training_CD2_Traceability_Requirements_TCVN_TayNinh_2026.pptx) | **Chuyên đề 2:** Yêu cầu kỹ thuật đối với hệ thống truy xuất nguồn gốc theo bộ tiêu chuẩn TCVN 12850:2019, TCVN 13274:2020 và TCVN 13275:2020 (3 nguồn dữ liệu Master/Transaction/Event, bảng tự kiểm tra tuân thủ). |
| [`Training_CD3_ELabel_and_Digital_Product_Passport_TayNinh_2026.pptx`](Training_CD3_ELabel_and_Digital_Product_Passport_TayNinh_2026.pptx) | **Chuyên đề 3:** Ghi nhãn điện tử (`elabel.gov.vn`, Điều 52–55 NĐ 37, lưu trữ >= 12 tháng kể từ HSD theo Khoản 3 Điều 53, cảnh báo thu hồi Khoản 7 Điều 52) và Hộ chiếu số của sản phẩm — DPP (Điều 32–34 NĐ 37, tích hợp mã UID NĐ 372). |
