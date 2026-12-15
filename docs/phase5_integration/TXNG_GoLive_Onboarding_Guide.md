# HƯỚNG DẪN ĐĂNG KÝ & TÍCH HỢP GO-LIVE LÊN CỔNG TXNG QUỐC GIA THỰC TẾ (PHASE 2)

**Dự án:** SAP-to-Vietnam Traceability Bridge (Clean Core PoC → Production Roadmap)  
**Tác giả & Kiến trúc sư giải pháp:** Lý Lê Minh (Minh Lê)  
**Cơ sở pháp lý:** Luật 78/2025/QH15, Nghị định 37/2026/NĐ-CP (Điều 23, 52, 53), Nghị định 372/2026/NĐ-CP & TCVN 12850 / 13274 / 13275  
**Cổng Thông tin Truy xuất Nguồn gốc Sản phẩm, Hàng hóa Quốc gia:** https://account.txng.gov.vn/home *(do Trung tâm Mã số, Mã vạch Quốc gia — NBC / GS1 Việt Nam vận hành)*

---

## 1. Vì sao Dữ liệu PoC Không Đăng tải lên Cổng `txng.gov.vn` Thật?

Trong phạm vi Proof of Concept (**Tổ hợp Chế biến Thanh long Long Châu — Plant `VN01`**), toàn bộ dữ liệu sản phẩm, mã GTIN (`08936012340013`..`0044`), mã địa điểm GLN (`8936012349009`) và chuỗi UID (`https://id.txng.gov.vn/01/.../10/...`) đều là **dữ liệu tổng hợp có kiểm soát (synthetic test dataset)**.

1. **Ràng buộc pháp lý & xác thực định danh thật:** Cổng TXNG Quốc gia (`txng.gov.vn`) yêu cầu xác thực pháp nhân thật (Giấy chứng nhận đăng ký doanh nghiệp, Mã số thuế, Chữ ký số USB Token / Remote Signing và mã tiền tố doanh nghiệp GS1 đầu `893` đã cấp phép tại NBC). Việc nạp dữ liệu thử nghiệm vào hạ tầng `.gov.vn` chính thức là không được phép.
2. **Giải pháp mô phỏng minh bạch trong PoC:** Hệ thống cung cấp **Live GS1 Digital Link Resolver** chạy thực tế tại `/01/{gtin_14}/10/{batch_ai10}` và **Cổng TXNG Mock** tại `/txng-portal` (song song với chuỗi URI chuẩn `https://id.txng.gov.vn/...` lưu trong `integration.int_audit_log`), giúp người kiểm thử trải nghiệm trọn vẹn luồng quét mã QR, xác thực Mod-10 và bật cảnh báo `RECALLED` mà không gây lỗi `NXDOMAIN` và không làm nhiễu dữ liệu quốc gia.

---

## 2. Quy trình 5 Bước Thủ công & Tích hợp Go-Live cho Doanh nghiệp Thực tế

Khi một doanh nghiệp chế biến nông sản vận hành **SAP S/4HANA** chuyển từ bản PoC sang triển khai **Production (Phase 2)** trên Cổng TXNG Quốc gia thật (`https://account.txng.gov.vn/home`), bộ phận Pháp chế / MDG / SAP Basis thực hiện theo 5 bước sau:

### Bước 1: Đăng ký & Xác thực Tài khoản Doanh nghiệp trên Cổng Quốc gia
- Truy cập https://account.txng.gov.vn/home và tạo tài khoản tổ chức/doanh nghiệp.
- Nộp hồ sơ pháp nhân: **Giấy chứng nhận Đăng ký Kinh doanh (GPKD)**, **Mã số thuế (MST)**, thông tin người đại diện pháp luật và gắn **Chữ ký số doanh nghiệp** để NBC phê duyệt định danh tổ chức trên nền tảng.

### Bước 2: Đăng ký / Liên kết Mã Doanh nghiệp GS1 (Tiền tố `893`) & GLN tại NBC
- Đăng ký hoặc đồng bộ **Mã doanh nghiệp GS1 Việt Nam (đầu `893`)** đã được cấp phép tại **Trung tâm Mã số, Mã vạch Quốc gia (NBC / VNPC)**.
- Khai báo và xác thực mã địa điểm **GLN-13** cho từng nhà máy (`WERKS`) và kho lưu trữ (`LGORT` — tương ứng bảng `governance.xref_location_gln` trong SAP Bridge).

### Bước 3: Khai báo Hồ sơ Sản phẩm GTIN & Tự Công bố Chất lượng
- Trên Cổng VNPC / TXNG Quốc gia, khai báo đầy đủ danh mục sản phẩm `FERT` theo từng cấp đóng gói (**GTIN-13** gói bán lẻ `PAC`, **GTIN-14** thùng vận chuyển `CS`).
- Đính kèm hồ sơ pháp lý bắt buộc theo **Khoản 7 Điều 23 NĐ 37/2026/NĐ-CP**: hình ảnh sản phẩm thực tế (`product_image_url`), bản tự công bố / tiêu chuẩn cơ sở (`applied_standard`), giấy chứng nhận **HACCP / ISO 22000 / GlobalGAP / VietGAP** và danh sách mã số vùng trồng (`Z_PUC_CODE`).

### Bước 4: Ký số Công bố Lô hàng hoặc Xin Cấp Tài khoản API Tích hợp Tự động
Doanh nghiệp có 2 mức vận hành tùy quy mô:
- **Mức thủ công (lô nhỏ):** Đăng nhập cổng, nhập/import thông tin lô sản xuất (`CHARG` / `AI 10`, NSX, HSD, nhật ký sự kiện CTE) và **ký số kích hoạt công bố** từng lô.
- **Mức tự động hóa Clean Core (khuyên dùng cho SAP S/4HANA):** Đăng ký với NBC để được cấp **Client Credentials (OAuth2 / mTLS API Key)** và Production Endpoint chính thức, sau đó:
  1. Thay thế biến cấu hình `MOCK_BASE_URL` trong [`src/integration/destination_adapter.py`](../../src/integration/destination_adapter.py) (hoặc iFlow trên **SAP BTP Integration Suite**) bằng Production Endpoint của VNPC & Cổng TXNG Quốc gia.
  2. Giữ nguyên lớp **MDG DQ Gate (`DQ-01..DQ-10`)**, **Pydantic Whitelist (`extra="forbid"`)**, **Target-Scoped `X-Idempotency-Key` (`HTTP 409`)**, và **Retry Queue + DLQ (`HTTP 503`)** đã kiểm chứng trong PoC.

### Bước 5: Nhận Mã UID GS1 Digital Link Chính thức & In Tem QR lên Bao bì
- Sau khi cổng phê duyệt sự kiện/lô hàng, hệ thống nhận về chuỗi **UID GS1 Digital Link** chính thức theo Nghị định 372/2026/NĐ-CP (hiệu lực từ `01/01/2027`) và lưu vết vào `integration.int_audit_log` với thời hạn tối thiểu `>= HSD + 12 tháng` (**Khoản 3 Điều 53 NĐ 37/2026**).
- Truyền dữ liệu tem QR chuẩn **TCVN 13275:2020** (quiet zone tối thiểu `4` modules, độ tương phản cao `#000000` trên nền `#FFFFFF`) xuống dây chuyền in nhãn bao bì `PAC` / thùng `CS` / Pa-lét `SSCC-18` và kiểm tra quét nghiệm thu trước khi hạch toán xuất kho `Mvt 601`.
