-- =============================================================================
-- SAP-to-Vietnam Traceability Bridge
-- File: sql/bi_star_schema_views.sql
-- Purpose: Power BI Star Schema Semantic Layer (schema: bi — 14 Views)
--          6 Dimension Views + 8 Fact & KPI Views powering 4 Dashboard Pages:
--            * Page 1: Data Quality & MDG Health
--            * Page 2: Traceability Overview & Mass Balance
--            * Page 3: Interactive Batch Recall Simulator (Anti-Double-Counting)
--            * Page 4: Integration Monitoring (VNPC / National TXNG / E-Label)
-- Architecture & Governance Rules:
--   * Idempotent reset via DROP SCHEMA IF EXISTS bi CASCADE; CREATE SCHEMA bi;
--   * All GS1 identifiers (gtin_14, gln_13, sscc_18) are TRIM(...)::TEXT so
--     Power BI preserves leading zeros and joins 1:* cleanly without CHAR padding.
--   * Privacy Hygiene: ZERO references to [RESTRICTED] commercial columns
--     (unit_price_vnd, contract_value_vnd).
-- =============================================================================

DROP SCHEMA IF EXISTS bi CASCADE;
CREATE SCHEMA bi;

COMMENT ON SCHEMA bi IS
    'Power BI Star Schema semantic layer (6 Dimensions + 8 Fact/KPI Views). Strictly excludes [RESTRICTED] commercial columns.';

-- =============================================================================
-- SECTION 1: 6 DIMENSION VIEWS (bi.dim_*)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. bi.dim_date — Continuous Calendar Dimension (2026-10-01 .. 2028-12-31)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_date AS
SELECT
    d::DATE                                                         AS date_key,
    EXTRACT(YEAR FROM d)::INTEGER                                   AS year_num,
    EXTRACT(QUARTER FROM d)::INTEGER                                AS quarter_num,
    ('Q' || EXTRACT(QUARTER FROM d)::INTEGER || '-' || EXTRACT(YEAR FROM d)::INTEGER)::TEXT
                                                                    AS quarter_label,
    EXTRACT(MONTH FROM d)::INTEGER                                  AS month_num,
    TRIM(TO_CHAR(d, 'Month'))::TEXT                                 AS month_name,
    TO_CHAR(d, 'YYYY-MM')::TEXT                                     AS year_month,
    EXTRACT(DAY FROM d)::INTEGER                                    AS day_of_month,
    TRIM(TO_CHAR(d, 'Day'))::TEXT                                   AS day_name
FROM generate_series('2026-10-01'::DATE, '2028-12-31'::DATE, INTERVAL '1 day') AS d;

COMMENT ON VIEW bi.dim_date IS
    'Calendar dimension covering operations and Decree 37 Art. 53 Cl. 3 retention horizon (2026-10-01 to 2028-12-31).';

-- -----------------------------------------------------------------------------
-- 2. bi.dim_product — Verified Clean Material Master (2 ROH + 4 FERT = 6 rows)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_product AS
SELECT
    m.matnr::TEXT                   AS matnr,
    m.maktx::TEXT                   AS product_name,
    m.mtart::TEXT                   AS mtart,
    m.meins::TEXT                   AS base_uom,
    m.ntgew                         AS net_weight_kg,
    TRIM(xp.gtin_14)::TEXT          AS pac_gtin_14,
    TRIM(xc.gtin_14)::TEXT          AS cs_gtin_14
FROM staging.stg_mara m
LEFT JOIN governance.xref_material_gtin xp
  ON xp.matnr = m.matnr AND xp.meinh = 'PAC'
LEFT JOIN governance.xref_material_gtin xc
  ON xc.matnr = m.matnr AND xc.meinh = 'CS'
WHERE EXISTS (
    SELECT 1
    FROM canonical.can_batches b
    WHERE b.matnr = m.matnr
);

COMMENT ON VIEW bi.dim_product IS
    'Clean product dimension (2 ROH + 4 FERT) excluding quarantined staging error SKUs; preserves leading zeros on PAC/CS GTIN-14.';

-- -----------------------------------------------------------------------------
-- 3. bi.dim_batch — Verified Clean Batches (5 ROH + 6 FERT = 11 rows) + UID Link
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_batch AS
WITH elabel_uids AS (
    SELECT DISTINCT ON (request_payload_sanitized->>'batch_ai10')
        request_payload_sanitized->>'batch_ai10'        AS batch_ai10,
        request_payload_sanitized->>'uid_digital_link'  AS uid_digital_link
    FROM integration.int_audit_log
    WHERE target_system = 'E_LABEL'
      AND sync_outcome = 'SUCCESS'
      AND request_payload_sanitized ? 'uid_digital_link'
    ORDER BY request_payload_sanitized->>'batch_ai10', synced_at DESC
),
roh_uids AS (
    SELECT DISTINCT ON (returned_uid_link)
        returned_uid_link
    FROM integration.int_audit_log
    WHERE target_system = 'NATIONAL_TXNG'
      AND sync_outcome = 'SUCCESS'
      AND returned_uid_link LIKE 'https://id.txng.gov.vn/251/%'
    ORDER BY returned_uid_link, synced_at DESC
)
SELECT
    b.batch_uid::TEXT                                   AS batch_uid,
    b.matnr::TEXT                                       AS matnr,
    m.maktx::TEXT                                       AS product_name,
    b.mtart::TEXT                                       AS mtart,
    TRIM(b.gtin_14)::TEXT                               AS gtin_14,
    b.batch_ai10::TEXT                                  AS batch_ai10,
    b.hsdat,
    b.vfdat,
    b.retention_until_date,
    b.puc_code::TEXT                                    AS puc_code,
    b.cert_std::TEXT                                    AS cert_std,
    b.moisture_pct,
    b.qa_status::TEXT                                   AS qa_status,
    b.recall_status::TEXT                               AS recall_status,
    b.recall_reason,
    COALESCE(eu.uid_digital_link, ru.returned_uid_link)::TEXT
                                                        AS uid_digital_link
FROM canonical.can_batches b
LEFT JOIN staging.stg_mara m
  ON m.matnr = b.matnr
LEFT JOIN elabel_uids eu
  ON eu.batch_ai10 = b.batch_ai10 AND b.mtart = 'FERT'
LEFT JOIN roh_uids ru
  ON ru.returned_uid_link = ('https://id.txng.gov.vn/251/' || b.batch_ai10) AND b.mtart = 'ROH';

COMMENT ON VIEW bi.dim_batch IS
    'Clean batch dimension (5 ROH + 6 FERT) enriched with Decree 372 GS1 Digital Link UID and Decree 37 retention date.';

-- -----------------------------------------------------------------------------
-- 4. bi.dim_partner — Business Partners with GLN-13 (3 Suppliers + 4 Customers)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_partner AS
SELECT
    TRIM(x.gln_13)::TEXT            AS gln_13,
    x.partner_type::TEXT            AS partner_type,
    x.partner_code::TEXT            AS partner_code,
    bp.partner_name::TEXT           AS partner_name,
    bp.region::TEXT                 AS region
FROM governance.xref_partner_gln x
JOIN staging.stg_bp bp
  ON bp.partner_code = x.partner_code
 AND bp.partner_type = x.partner_type;

COMMENT ON VIEW bi.dim_partner IS
    'Normalized supplier & customer dimension keyed by trimmed TEXT GLN-13.';

-- -----------------------------------------------------------------------------
-- 5. bi.dim_location — Plant & Storage Locations with GLN-13 (VN01, SL01, SL02)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_location AS
SELECT
    TRIM(x.gln_13)::TEXT            AS gln_13,
    x.werks::TEXT                   AS werks,
    x.lgort::TEXT                   AS lgort,
    l.loc_name::TEXT                AS loc_name,
    l.loc_type::TEXT                AS loc_type
FROM governance.xref_location_gln x
JOIN staging.stg_locations l
  ON l.werks = x.werks
 AND l.lgort = x.lgort;

COMMENT ON VIEW bi.dim_location IS
    'Plant & storage location dimension (VN01, SL01, SL02) keyed by trimmed TEXT GLN-13.';

-- -----------------------------------------------------------------------------
-- 6. bi.dim_dq_rule — Official 10-Rule Data Quality Governance Catalog
-- -----------------------------------------------------------------------------
CREATE VIEW bi.dim_dq_rule AS
SELECT
    v.rule_id::TEXT                 AS rule_id,
    v.rule_name_vi::TEXT            AS rule_name_vi,
    v.rule_category::TEXT           AS rule_category,
    v.default_severity::TEXT        AS default_severity,
    v.charter_fault_ref::TEXT       AS charter_fault_ref
FROM (
    VALUES
        ('DQ-01', 'Thiếu mã GTIN bắt buộc trên thành phẩm FERT',           'Master Data',   'CRITICAL', 'Charter Fault #1'),
        ('DQ-02', 'Sai chữ số kiểm tra GS1 Mod-10 (GTIN / GLN / SSCC)',    'Master Data',   'CRITICAL', 'Charter Fault #2'),
        ('DQ-03', 'Trùng mã GTIN-14 giữa các SKU / quy cách đóng gói',     'Master Data',   'CRITICAL', 'Charter Fault #3'),
        ('DQ-04', 'Thiếu hoặc chưa đăng ký mã địa điểm / đối tác GLN-13',  'Master Data',   'CRITICAL', 'Charter Fault #4'),
        ('DQ-05', 'Mã lô CHARG vi phạm chuẩn GS1 AI (10)',                 'Master Data',   'CRITICAL', 'Charter Fault #5'),
        ('DQ-06', 'Ngày QA trước ngày nhập kho GR 101 hoặc HSD <= NSX',    'Transactional', 'CRITICAL', 'Charter Fault #6'),
        ('DQ-07', 'Số lượng giao dịch vật tư hoặc Pa-lét <= 0',            'Transactional', 'CRITICAL', 'Charter Fault #7'),
        ('DQ-08', 'Lệnh sản xuất nhập TP 101 nhưng thiếu xuất NL 261',     'Traceability',  'CRITICAL', 'Charter Fault #8'),
        ('DQ-09', 'Lô xuất bán chưa đạt QA PASSED hoặc độ ẩm >= 15%',      'Traceability',  'CRITICAL', 'Bonus Agri-QA Rule'),
        ('DQ-10', 'Lệnh sản xuất lệch cân đối khối lượng Mass Balance',    'Mass Balance',  'CRITICAL', 'Bonus Mass Balance Gate')
) AS v(rule_id, rule_name_vi, rule_category, default_severity, charter_fault_ref);

COMMENT ON VIEW bi.dim_dq_rule IS
    'Static dimension describing all 10 Data Quality Gate rules (DQ-01..DQ-10) for Power BI Page 1 slicing & tooltips.';

-- =============================================================================
-- SECTION 2: 8 FACT & KPI VIEWS (bi.fact_* & bi.kpi_*)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 7. bi.fact_dq_exceptions — Quarantine Exception Fact (Power BI Page 1)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_dq_exceptions AS
SELECT
    exception_id,
    run_id::TEXT                                                AS run_id,
    rule_id::TEXT                                               AS rule_id,
    severity::TEXT                                              AS severity,
    source_table::TEXT                                          AS source_table,
    record_key::TEXT                                            AS record_key,
    field_name::TEXT                                            AS field_name,
    bad_value,
    error_message,
    (detected_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE         AS detected_date,
    detected_at,
    resolved_flag
FROM governance.dq_exceptions;

COMMENT ON VIEW bi.fact_dq_exceptions IS
    'Data Quality Gate exception fact table for Power BI Page 1 (DQ & MDG Health).';

-- -----------------------------------------------------------------------------
-- 8. bi.kpi_dq_staging_metrics — Live Dynamic Staging & MDG KPI Row (Page 1)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.kpi_dq_staging_metrics AS
WITH counts AS (
    SELECT
        (
            (SELECT COUNT(*) FROM staging.stg_mara)
          + (SELECT COUNT(*) FROM staging.stg_marm)
          + (SELECT COUNT(*) FROM staging.stg_mean)
          + (SELECT COUNT(*) FROM staging.stg_locations)
          + (SELECT COUNT(*) FROM staging.stg_bp)
          + (SELECT COUNT(*) FROM staging.stg_mch1)
          + (SELECT COUNT(*) FROM staging.stg_batch_qa)
          + (SELECT COUNT(*) FROM staging.stg_ekko)
          + (SELECT COUNT(*) FROM staging.stg_afko)
          + (SELECT COUNT(*) FROM staging.stg_matdoc)
          + (SELECT COUNT(*) FROM staging.stg_likp)
          + (SELECT COUNT(*) FROM staging.stg_handling_unit)
        )::BIGINT AS total_staging_records,
        (
            SELECT COUNT(DISTINCT (source_table, record_key))::BIGINT
            FROM governance.dq_exceptions
            WHERE severity = 'CRITICAL' AND resolved_flag = FALSE
        ) AS distinct_critical_records,
        (
            SELECT COUNT(*)::BIGINT
            FROM governance.dq_exceptions
            WHERE resolved_flag = FALSE
        ) AS total_exceptions_open,
        (
            SELECT COUNT(DISTINCT (m.matnr, u.meinh))::BIGINT
            FROM staging.stg_mara m
            JOIN staging.stg_marm u ON u.matnr = m.matnr
            WHERE m.mtart = 'FERT' AND u.meinh IN ('PAC', 'CS')
        ) AS total_fert_gtin_pairs,
        (
            SELECT COUNT(*)::BIGINT
            FROM governance.xref_material_gtin
            WHERE is_valid_mod10 = TRUE
        ) AS valid_fert_gtin_pairs,
        (
            (SELECT COUNT(*) FROM governance.xref_location_gln)
          + (SELECT COUNT(*) FROM governance.xref_partner_gln)
        )::BIGINT AS total_registered_glns,
        (
            (SELECT COUNT(*) FROM governance.xref_location_gln)
          + (SELECT COUNT(*) FROM governance.xref_partner_gln)
        )::BIGINT AS valid_registered_glns
)
SELECT
    total_staging_records,
    distinct_critical_records,
    total_exceptions_open,
    total_fert_gtin_pairs,
    valid_fert_gtin_pairs,
    total_registered_glns,
    valid_registered_glns,
    ROUND(
        GREATEST(0, total_staging_records - distinct_critical_records)::NUMERIC
        / NULLIF(total_staging_records, 0),
        4
    ) AS overall_dq_pass_rate_pct,
    ROUND(
        valid_fert_gtin_pairs::NUMERIC / NULLIF(total_fert_gtin_pairs, 0),
        4
    ) AS valid_gtin_pct,
    ROUND(
        valid_registered_glns::NUMERIC / NULLIF(total_registered_glns, 0),
        4
    ) AS valid_gln_pct
FROM counts;

COMMENT ON VIEW bi.kpi_dq_staging_metrics IS
    'Single-row dynamically computed DQ & MDG KPI summary (ratios 0..1 + raw numerators/denominators for DAX DIVIDE).';

-- -----------------------------------------------------------------------------
-- 9. bi.fact_cte_events — Canonical CTE Events & Line Items (49 rows, Page 2)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_cte_events AS
SELECT
    i.item_id,
    e.event_id::TEXT                                            AS event_id,
    e.cte_type::TEXT                                            AS cte_type,
    (e.event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE          AS event_date,
    e.event_ts,
    TRIM(e.location_gln)::TEXT                                  AS location_gln,
    TRIM(e.partner_gln)::TEXT                                   AS partner_gln,
    e.sap_doc_type::TEXT                                        AS sap_doc_type,
    e.sap_doc_ref::TEXT                                         AS sap_doc_ref,
    e.sap_bwart::TEXT                                           AS sap_bwart,
    i.item_role::TEXT                                           AS item_role,
    i.batch_uid::TEXT                                           AS batch_uid,
    TRIM(i.gtin_14)::TEXT                                       AS gtin_14,
    TRIM(i.sscc_18)::TEXT                                       AS sscc_18,
    i.qty_entry,
    i.uom_entry::TEXT                                           AS uom_entry,
    i.qty_kg,
    e.retention_until_date
FROM canonical.can_cte_events e
JOIN canonical.can_cte_event_items i
  ON i.event_id = e.event_id;

COMMENT ON VIEW bi.fact_cte_events IS
    'Event-item grain CTE fact table (SSOT) for Power BI Page 2 timeline & event distribution analytics.';

-- -----------------------------------------------------------------------------
-- 10. bi.fact_mass_balance_production — Stage 1 Mass Balance by AUFNR (4 rows)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_mass_balance_production AS
SELECT
    aufnr::TEXT                                                 AS aufnr,
    event_id::TEXT                                              AS event_id,
    (event_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE            AS event_date,
    event_ts,
    TRIM(location_gln)::TEXT                                    AS location_gln,
    input_261_kg,
    output_101_kg,
    scrap_551_kg,
    process_loss_kg,
    accounted_output_kg,
    variance_kg,
    variance_pct,
    yield_pct,
    is_balanced
FROM canonical.v_mass_balance_production;

COMMENT ON VIEW bi.fact_mass_balance_production IS
    'Stage 1 Production Mass Balance fact view (4 orders, 0.000 KG variance) for Power BI Page 2.';

-- -----------------------------------------------------------------------------
-- 11. bi.fact_mass_balance_fg — Stage 2 Mass Balance by FERT Batch (6 rows)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_mass_balance_fg AS
SELECT
    batch_uid::TEXT                                             AS batch_uid,
    matnr::TEXT                                                 AS matnr,
    product_name::TEXT                                          AS product_name,
    TRIM(gtin_14)::TEXT                                         AS gtin_14,
    batch_ai10::TEXT                                            AS batch_ai10,
    hsdat,
    vfdat,
    retention_until_date,
    moisture_pct,
    qa_status::TEXT                                             AS qa_status,
    recall_status::TEXT                                         AS recall_status,
    produced_101_kg,
    shipped_601_kg,
    fg_scrap_kg,
    on_hand_sl02_kg,
    accounted_total_kg,
    variance_kg,
    is_balanced,
    CASE
        WHEN shipped_601_kg <= 0 THEN 'IN_STOCK_SL02'
        WHEN on_hand_sl02_kg > 0 THEN 'PARTIALLY_SHIPPED'
        ELSE 'FULLY_SHIPPED'
    END::TEXT                                                   AS dispatch_status
FROM canonical.v_mass_balance_finished_goods;

COMMENT ON VIEW bi.fact_mass_balance_fg IS
    'Stage 2 Finished Goods Mass Balance & SL02 on-hand inventory fact view (6 FERT batches) for Power BI Page 2.';

-- -----------------------------------------------------------------------------
-- 12. bi.fact_recall_trace — Interactive Recall Simulator Fact (Page 3)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_recall_trace AS
SELECT
    rm_batch_uid::TEXT                                          AS rm_batch_uid,
    rm_matnr::TEXT                                              AS rm_matnr,
    rm_material_name::TEXT                                      AS rm_material_name,
    rm_batch_ai10::TEXT                                         AS rm_batch_ai10,
    rm_puc_code::TEXT                                           AS rm_puc_code,
    rm_cert_std::TEXT                                           AS rm_cert_std,
    (rm_batch_ai10 || ' (' || COALESCE(rm_puc_code, 'N/A') || ')')::TEXT
                                                                AS rm_display_label,
    hop_depth,
    aufnr::TEXT                                                 AS aufnr,
    allocation_ratio,
    path_display::TEXT                                          AS path_display,
    fg_batch_uid::TEXT                                          AS fg_batch_uid,
    fg_matnr::TEXT                                              AS fg_matnr,
    fg_product_name::TEXT                                       AS fg_product_name,
    (fg_batch_ai10 || ' - ' || fg_matnr)::TEXT                  AS fg_display_label,
    TRIM(fg_gtin_14)::TEXT                                      AS fg_gtin_14,
    fg_batch_ai10::TEXT                                         AS fg_batch_ai10,
    fg_hsdat,
    fg_vfdat,
    fg_retention_until_date,
    fg_recall_status::TEXT                                      AS fg_recall_status,
    dispatch_status::TEXT                                       AS dispatch_status,
    batch_produced_kg,
    batch_total_shipped_kg,
    batch_on_hand_sl02_kg,
    vbeln::TEXT                                                 AS vbeln,
    TRIM(sscc_18)::TEXT                                         AS sscc_18,
    TRIM(carton_gtin_14)::TEXT                                  AS carton_gtin_14,
    carton_qty,
    hu_shipped_kg,
    customer_code::TEXT                                         AS customer_code,
    customer_name::TEXT                                         AS customer_name,
    TRIM(customer_gln)::TEXT                                    AS customer_gln,
    customer_region::TEXT                                       AS customer_region
FROM canonical.v_forward_trace_recall;

COMMENT ON VIEW bi.fact_recall_trace IS
    'Interactive Batch Recall Simulator fact view (Power BI Page 3). Use SUMX(VALUES(fg_batch_uid), MAX(batch_*_kg)) in DAX to prevent double-counting on N->1 merged batches.';

-- -----------------------------------------------------------------------------
-- 13. bi.fact_integration_audit — External API Dispatch Audit Fact (Page 4)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_integration_audit AS
SELECT
    audit_id,
    event_id::TEXT                                              AS event_id,
    target_system::TEXT                                         AS target_system,
    idempotency_key::TEXT                                       AS idempotency_key,
    http_status,
    CASE http_status
        WHEN 201 THEN '201 Created'
        WHEN 200 THEN '200 OK'
        WHEN 409 THEN '409 Conflict'
        WHEN 503 THEN '503 Unavailable'
        ELSE http_status::TEXT
    END::TEXT                                                   AS http_status_label,
    sync_outcome::TEXT                                          AS sync_outcome,
    (returned_uid_link IS NOT NULL)                             AS has_uid_link,
    returned_uid_link::TEXT                                     AS returned_uid_link,
    (synced_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE           AS synced_date,
    synced_at,
    retention_until_date
FROM integration.int_audit_log;

COMMENT ON VIEW bi.fact_integration_audit IS
    'Append-only integration API dispatch fact view (Power BI Page 4) tracking SUCCESS, SKIPPED_409, RETRY_503, and UID issuance.';

-- -----------------------------------------------------------------------------
-- 14. bi.fact_retry_queue — Resilient Retry Queue & DLQ Monitoring Fact (Page 4)
-- -----------------------------------------------------------------------------
CREATE VIEW bi.fact_retry_queue AS
SELECT
    retry_id,
    event_id::TEXT                                              AS event_id,
    target_system::TEXT                                         AS target_system,
    idempotency_key::TEXT                                       AS idempotency_key,
    retry_count,
    max_retries,
    status::TEXT                                                AS status,
    next_retry_at,
    last_error
FROM integration.int_retry_queue;

COMMENT ON VIEW bi.fact_retry_queue IS
    'Retry queue recovery & Dead Letter Queue fact view (Power BI Page 4).';
