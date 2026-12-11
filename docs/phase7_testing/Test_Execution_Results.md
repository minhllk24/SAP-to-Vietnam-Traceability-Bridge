# KẾT QUẢ THỰC THI KIỂM THỬ TOÀN TRÌNH (TEST EXECUTION RESULTS — PHASE 7)

**Dự án:** SAP-to-Vietnam Traceability Bridge (Clean Core PoC — Tổ hợp Chế biến Thanh long Long Châu)  
**Tác giả / Thực thi kiểm thử:** Lý Lê Minh (Minh Lê)  
**Ngày thực thi:** `2026-12-11`  
**Bộ kiểm thử:** [`tests/test_pipeline.py`](../../tests/test_pipeline.py)  
**Ma trận kiểm thử đối chiếu 1:1:** [`Test_Cases_Matrix.xlsx`](Test_Cases_Matrix.xlsx)  
**Biên bản diễn tập thu hồi:** [`Mock_Recall_Drill_Report.md`](Mock_Recall_Drill_Report.md)

---

## 1. Môi trường Kiểm thử (Execution Environment)

| Thành phần | Thông số thực tế |
| :--- | :--- |
| **Lệnh chạy kiểm thử** | `py -m pytest -v tests/test_pipeline.py` |
| **Hệ điều hành** | Windows (`win32`) |
| **Python Runtime** | `Python 3.14.2` |
| **Test Runner** | `pytest 9.2.0` (`pluggy 1.7.0`, `anyio 4.16.0`) |
| **Cơ sở dữ liệu Live** | PostgreSQL (`localhost:5432` — Database `sap_traceability_bridge`) |
| **Mock National Platform** | `FastAPI TestClient` in-process ASGI (`src.integration.mock_national_api:app`) — không cần bật `uvicorn` ngoài |
| **Kiểm tra kiểu tĩnh (`pyrefly`)** | **`0 errors`** trên `tests/test_pipeline.py` |
| **Tổng thời gian thực thi** | **`13.84 giây`** (toàn bộ 18 test cases có reset DDL live + đồng bộ API + diễn tập thu hồi) |

---

## 2. Bảng Tổng hợp Kết quả theo 4 Nhóm Kiểm thử (`18/18 PASS — 100.00%`)

| Nhóm Kiểm thử (`Test Class`) | Use Case | Mã Test Cases | Tổng số | Passed | Failed | Tỷ lệ Đạt |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: |
| **Group 1 — Happy Path & Genealogy** (`TestGroup1HappyPathAndGenealogy`) | `UC-01` | `TC_HP_01`..`TC_HP_06` | `6` | **`6`** | `0` | **`100.00%`** |
| **Group 2 — Data Quality Gate** (`TestGroup2DataQualityGate`) | `UC-02` | `TC_DQ_01`..`TC_DQ_04` | `4` | **`4`** | `0` | **`100.00%`** |
| **Group 3 — Integration Failover & Privacy** (`TestGroup3IntegrationFailoverAndPrivacy`) | `UC-03` | `TC_INT_01`..`TC_INT_06` | `6` | **`6`** | `0` | **`100.00%`** |
| **Group 4 — Mock Recall Drill** (`TestGroup4MockRecallDrill`) | `UC-04` | `TC_REC_01`..`TC_REC_02` | `2` | **`2`** | `0` | **`100.00%`** |
| **TỔNG CỘNG (TOÀN TRÌNH)** | **`UC-01..UC-04`** | **18 Test Cases** | **`18`** | **`18`** | **`0`** | **`100.00%`** |

---

## 3. Log Nguyên văn Thực thi (`py -m pytest -v tests/test_pipeline.py`)

```text
============================= test session starts =============================
platform win32 -- Python 3.14.2, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Ly Le Minh\AppData\Local\Python\pythoncore-3.14-64\python.exe
cachedir: .pytest_cache
rootdir: D:\SAP SELF PROJECT\Project_SAP_to_Vietnam_Traceability_Bridge
plugins: anyio-4.16.0
collecting ... collected 18 items

tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_01_gs1_utils_unit PASSED [  5%]
tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_02_clean_pipeline_end_to_end PASSED [ 11%]
tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_03_mapper_idempotency_rerun PASSED [ 16%]
tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_04_backward_trace_merged_batch PASSED [ 22%]
tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_05_forward_trace_split_batch PASSED [ 27%]
tests/test_pipeline.py::TestGroup1HappyPathAndGenealogy::test_tc_hp_06_dual_stage_mass_balance_and_retention PASSED [ 33%]
tests/test_pipeline.py::TestGroup2DataQualityGate::test_tc_dq_01_dirty_catches_all_10_rules PASSED [ 38%]
tests/test_pipeline.py::TestGroup2DataQualityGate::test_tc_dq_02_zero_false_positives_on_clean_baseline PASSED [ 44%]
tests/test_pipeline.py::TestGroup2DataQualityGate::test_tc_dq_03_quarantine_isolation_canonical_unchanged PASSED [ 50%]
tests/test_pipeline.py::TestGroup2DataQualityGate::test_tc_dq_04_bi_star_schema_anti_double_count_and_privacy PASSED [ 55%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_01_happy_path_sync_and_uid_issuance PASSED [ 61%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_02_idempotency_409_duplicate_blocked PASSED [ 66%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_03_http_503_retry_queue_recovery PASSED [ 72%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_04_dead_letter_queue_max_retries PASSED [ 77%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_05_privacy_guard_and_422_rejection PASSED [ 83%]
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_06_regulator_view_9_fields PASSED [ 88%]
tests/test_pipeline.py::TestGroup4MockRecallDrill::test_tc_rec_01_full_mock_recall_drill_split_batch PASSED [ 94%]
tests/test_pipeline.py::TestGroup4MockRecallDrill::test_tc_rec_02_recall_drill_merged_batch_check PASSED [ 100%]

============================== warnings summary ===============================
C:\Users\Ly Le Minh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Ly Le Minh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_01_happy_path_sync_and_uid_issuance
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_02_idempotency_409_duplicate_blocked
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_03_http_503_retry_queue_recovery
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_04_dead_letter_queue_max_retries
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_05_privacy_guard_and_422_rejection
tests/test_pipeline.py::TestGroup3IntegrationFailoverAndPrivacy::test_tc_int_06_regulator_view_9_fields
tests/test_pipeline.py::TestGroup4MockRecallDrill::test_tc_rec_01_full_mock_recall_drill_split_batch
  C:\Users\Ly Le Minh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\httpx\_client.py:1144: StarletteDeprecationWarning: You should not use the 'timeout' argument with the TestClient. See https://github.com/Kludex/starlette/issues/1108 for more information.
    return self.request(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 18 passed, 8 warnings in 13.84s =======================
```

*(Ghi chú kỹ thuật: 8 cảnh báo `StarletteDeprecationWarning` phát sinh từ nội bộ thư viện `fastapi.testclient`/`httpx` trên Python 3.14, không ảnh hưởng tới bất kỳ assertion nghiệp vụ hay giao dịch HTTP thực tế nào.)*

---

## 4. Đối chiếu Tiêu chí Nghiệm thu Exit Gate Phase 7

| STT | Tiêu chí Exit Gate Phase 7 | Kết quả Kiểm chứng Thực tế | Trạng thái |
| :-: | :--- | :--- | :---: |
| **1** | Phủ trọn 4 Use Cases (`UC-01`..`UC-04`) và toàn bộ RTM (`FR-01`..`FR-12`, `NFR-01`..`NFR-06`) | 18/18 test cases ánh xạ 1:1 với `Test_Cases_Matrix.xlsx` | **PASS** |
| **2** | Tự động hóa 100% không phụ thuộc server ngoài (`TestClient` + Live PostgreSQL) | `18 passed, 0 failed` trong `13.84s` | **PASS** |
| **3** | Data Quality Gate bắt đủ `DQ-01`..`DQ-10`, `0` False Positives & `0` lỗi lọt vào Canonical | `16/16` lỗi cô lập bị chặn, `8` bảng sạch trùng khớp `100%` clean mode | **PASS** |
| **4** | Cân đối khối lượng 2 chặng & chống cộng dồn trùng BI đạt sai lệch tuyệt đối `0.000 KG` | Chặng 1 (`3,600 KG`), Chặng 2 (`430 KG`), Gộp lô `M01` (`70.000 KG`) | **PASS** |
| **5** | Chịu lỗi tích hợp (`HTTP 409`, `HTTP 503` Retry Queue `33/33`, `DEAD_LETTER`) & Bảo mật `0` rò rỉ | `47/47` Audit Log sạch, `HTTP 422` chặn trường cấm, Regulator View đủ 9 trường | **PASS** |
| **6** | Diễn tập thu hồi giả định `MRD-2026-001` đạt SLA `< 5 phút` & đồng bộ `RECALLED` công khai | Thực tế `0.90s`, khoanh vùng `2/2` lô (`120.000 KG = 70 SL02 + 50 Market`), lưu vết đến `2028-11-03` | **PASS** |
| **7** | Khôi phục sạch trạng thái BI Showcase (`py -m src.prepare_bi_demo`) sau khi chạy `pytest` | Đã tái lập sạch `16` lỗi DQ, `11` lô `ACTIVE`, `86` Audit Log, `14` BI Views cho Power BI | **PASS** |

**Kết luận:** Hệ thống **ĐẠT ĐẦY ĐỦ TIÊU CHÍ EXIT GATE PHASE 7**, sẵn sàng chốt Phase 7 và chuyển sang **Phase 8 (Portfolio Packaging & Interview Preparation)**.
