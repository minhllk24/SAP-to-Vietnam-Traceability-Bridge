-- =============================================================================
-- SAP-to-Vietnam Traceability Bridge
-- File: sql/genealogy_views.sql
-- Purpose: Enterprise Recursive Batch Genealogy, Mock Recall, Dual-Stage
--          Mass Balance & Data Quality Analytics Views (PostgreSQL 16)
-- Architecture & Governance Rules:
--   * Idempotent re-execution via DROP VIEW IF EXISTS ... CASCADE + CREATE VIEW.
--   * Multi-hop N-N traversal uses WITH RECURSIVE with cycle prevention
--     (NOT (child = ANY(batch_path))).
--   * Anti-Double-Counting: Mass Balance views aggregate exclusively from SSOT
--     canonical.can_cte_event_items (never raw edge multiplication).
--   * Recall Completeness: v_forward_trace_recall uses LEFT JOIN to Handling
--     Units so unsold SL02 inventory batches (e.g., FG20261103R02) are never
--     omitted during internal quarantine.
--   * Privacy Hygiene: ZERO references to [RESTRICTED] commercial columns
--     (staging.stg_ekko.unit_price_vnd, staging.stg_likp.contract_value_vnd).
-- =============================================================================

DROP VIEW IF EXISTS governance.v_mdg_kpi_snapshot           CASCADE;
DROP VIEW IF EXISTS governance.v_dq_health_summary          CASCADE;
DROP VIEW IF EXISTS canonical.v_forward_trace_recall        CASCADE;
DROP VIEW IF EXISTS canonical.v_backward_trace              CASCADE;
DROP VIEW IF EXISTS canonical.v_mass_balance_finished_goods CASCADE;
DROP VIEW IF EXISTS canonical.v_mass_balance_production     CASCADE;
DROP VIEW IF EXISTS canonical.v_batch_genealogy_recursive   CASCADE;

-- =============================================================================
-- 1. canonical.v_batch_genealogy_recursive
--    Multi-level N-N directed genealogy graph with cycle prevention
-- =============================================================================
CREATE VIEW canonical.v_batch_genealogy_recursive AS
WITH RECURSIVE rec AS (
    -- Anchor: direct 1-hop production edges (Raw -> Finished / Semi-Finished)
    SELECT
        g.parent_batch_uid                                      AS ancestor_batch_uid,
        g.child_batch_uid                                       AS descendant_batch_uid,
        1                                                       AS hop_depth,
        g.aufnr                                                 AS direct_aufnr,
        g.allocation_ratio::NUMERIC(12,6)                       AS cumulative_ratio,
        g.allocated_input_kg,
        g.allocated_output_kg,
        g.allocated_scrap_kg,
        g.allocated_process_loss_kg,
        ARRAY[g.parent_batch_uid::TEXT, g.child_batch_uid::TEXT] AS batch_path
    FROM canonical.can_batch_genealogy g

    UNION ALL

    -- Recursive step: extend multi-level chains with cycle guard
    SELECT
        r.ancestor_batch_uid,
        g.child_batch_uid                                       AS descendant_batch_uid,
        r.hop_depth + 1                                         AS hop_depth,
        g.aufnr                                                 AS direct_aufnr,
        ROUND((r.cumulative_ratio * g.allocation_ratio), 6)::NUMERIC(12,6)
                                                                AS cumulative_ratio,
        ROUND((r.allocated_input_kg * g.allocation_ratio), 3)::NUMERIC(12,3)
                                                                AS allocated_input_kg,
        g.allocated_output_kg,
        ROUND((r.allocated_scrap_kg * g.allocation_ratio), 3)::NUMERIC(12,3)
                                                                AS allocated_scrap_kg,
        ROUND((r.allocated_process_loss_kg * g.allocation_ratio), 3)::NUMERIC(12,3)
                                                                AS allocated_process_loss_kg,
        r.batch_path || g.child_batch_uid::TEXT                 AS batch_path
    FROM rec r
    JOIN canonical.can_batch_genealogy g
      ON g.parent_batch_uid = r.descendant_batch_uid
    WHERE NOT (g.child_batch_uid::TEXT = ANY(r.batch_path))
)
SELECT
    ancestor_batch_uid,
    descendant_batch_uid,
    hop_depth,
    direct_aufnr,
    cumulative_ratio,
    allocated_input_kg,
    allocated_output_kg,
    allocated_scrap_kg,
    allocated_process_loss_kg,
    batch_path,
    array_to_string(batch_path, ' -> ') AS path_display
FROM rec;

COMMENT ON VIEW canonical.v_batch_genealogy_recursive IS
    'Multi-hop N-N batch genealogy traversal using WITH RECURSIVE with cycle prevention and cumulative allocation ratios.';

-- =============================================================================
-- 2. canonical.v_backward_trace
--    Finished Batch -> Production Order -> Raw Batch -> Supplier GLN / PUC / QA
-- =============================================================================
CREATE VIEW canonical.v_backward_trace AS
WITH raw_receiving AS (
    SELECT DISTINCT ON (i.batch_uid)
        i.batch_uid,
        e.sap_doc_ref   AS po_number,
        e.event_ts      AS received_ts,
        e.partner_gln   AS supplier_gln,
        e.location_gln  AS receiving_loc_gln
    FROM canonical.can_cte_events e
    JOIN canonical.can_cte_event_items i
      ON i.event_id = e.event_id
    WHERE e.cte_type = 'RECEIVING'
      AND i.item_role = 'INPUT'
    ORDER BY i.batch_uid, e.event_ts ASC
)
SELECT
    fg.batch_uid                AS fg_batch_uid,
    fg.matnr                    AS fg_matnr,
    m_fg.maktx                  AS fg_product_name,
    fg.gtin_14                  AS fg_gtin_14,
    fg.batch_ai10               AS fg_batch_ai10,
    fg.hsdat                    AS fg_hsdat,
    fg.vfdat                    AS fg_vfdat,
    fg.moisture_pct             AS fg_moisture_pct,
    fg.recall_status            AS fg_recall_status,
    r.hop_depth,
    r.direct_aufnr              AS aufnr,
    rm.batch_uid                AS rm_batch_uid,
    rm.matnr                    AS rm_matnr,
    m_rm.maktx                  AS rm_material_name,
    rm.batch_ai10               AS rm_batch_ai10,
    rm.puc_code,
    rm.cert_std,
    rm.qa_status                AS rm_qa_status,
    recv.po_number,
    recv.received_ts,
    xp.partner_code             AS supplier_code,
    bp.partner_name             AS supplier_name,
    recv.supplier_gln,
    recv.receiving_loc_gln,
    bp.region                   AS origin_region,
    r.cumulative_ratio          AS allocation_ratio,
    r.allocated_input_kg,
    r.allocated_output_kg,
    r.path_display
FROM canonical.v_batch_genealogy_recursive r
JOIN canonical.can_batches fg
  ON fg.batch_uid = r.descendant_batch_uid
 AND fg.mtart = 'FERT'
JOIN canonical.can_batches rm
  ON rm.batch_uid = r.ancestor_batch_uid
 AND rm.mtart = 'ROH'
LEFT JOIN staging.stg_mara m_fg
  ON m_fg.matnr = fg.matnr
LEFT JOIN staging.stg_mara m_rm
  ON m_rm.matnr = rm.matnr
LEFT JOIN raw_receiving recv
  ON recv.batch_uid = rm.batch_uid
LEFT JOIN governance.xref_partner_gln xp
  ON xp.gln_13 = recv.supplier_gln
 AND xp.partner_type = 'SUPPLIER'
LEFT JOIN staging.stg_bp bp
  ON bp.partner_code = xp.partner_code
 AND bp.partner_type = 'SUPPLIER';

COMMENT ON VIEW canonical.v_backward_trace IS
    'One-step/multi-step backward trace from Finished Goods batch to Production Order, Raw Material batches, Supplier GLN, PUC, and QA metadata.';

-- =============================================================================
-- 3. canonical.v_mass_balance_production
--    Stage 1 Mass Balance by Production Order (AUFNR) from SSOT event_items
-- =============================================================================
CREATE VIEW canonical.v_mass_balance_production AS
WITH order_totals AS (
    SELECT
        e.sap_doc_ref                                                               AS aufnr,
        e.event_id,
        e.event_ts,
        e.location_gln,
        COALESCE(SUM(CASE WHEN i.item_role = 'INPUT'        THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
                                                                                    AS input_261_kg,
        COALESCE(SUM(CASE WHEN i.item_role = 'OUTPUT'       THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
                                                                                    AS output_101_kg,
        COALESCE(SUM(CASE WHEN i.item_role = 'SCRAP'        THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
                                                                                    AS scrap_551_kg,
        COALESCE(SUM(CASE WHEN i.item_role = 'PROCESS_LOSS' THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
                                                                                    AS process_loss_kg
    FROM canonical.can_cte_events e
    JOIN canonical.can_cte_event_items i
      ON i.event_id = e.event_id
    WHERE e.cte_type = 'TRANSFORMATION'
    GROUP BY e.sap_doc_ref, e.event_id, e.event_ts, e.location_gln
)
SELECT
    aufnr,
    event_id,
    event_ts,
    location_gln,
    input_261_kg,
    output_101_kg,
    scrap_551_kg,
    process_loss_kg,
    (output_101_kg + scrap_551_kg + process_loss_kg)::NUMERIC(12,3)                 AS accounted_output_kg,
    (input_261_kg - (output_101_kg + scrap_551_kg + process_loss_kg))::NUMERIC(12,3)
                                                                                    AS variance_kg,
    CASE
        WHEN input_261_kg > 0
        THEN ROUND(((input_261_kg - (output_101_kg + scrap_551_kg + process_loss_kg)) / input_261_kg) * 100.0, 4)
        ELSE 0.0000
    END                                                                             AS variance_pct,
    CASE
        WHEN input_261_kg > 0
        THEN ROUND((output_101_kg / input_261_kg) * 100.0, 2)
        ELSE 0.00
    END                                                                             AS yield_pct,
    (ABS(input_261_kg - (output_101_kg + scrap_551_kg + process_loss_kg)) <= 0.001) AS is_balanced
FROM order_totals;

COMMENT ON VIEW canonical.v_mass_balance_production IS
    'Stage 1 Production Mass Balance SSOT per AUFNR: Input (261) = Output (101) + Physical Scrap (551) + Moisture Process Loss.';

-- =============================================================================
-- 4. canonical.v_mass_balance_finished_goods
--    Stage 2 Mass Balance per Finished Batch (Produced = Shipped + On-Hand SL02 + FG Scrap)
-- =============================================================================
CREATE VIEW canonical.v_mass_balance_finished_goods AS
WITH fg_movements AS (
    SELECT
        i.batch_uid,
        COALESCE(SUM(CASE WHEN e.cte_type = 'TRANSFORMATION' AND i.item_role = 'OUTPUT'  THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
            AS produced_101_kg,
        COALESCE(SUM(CASE WHEN e.cte_type = 'SHIPPING'       AND i.item_role = 'SHIPPED' THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
            AS shipped_601_kg,
        COALESCE(SUM(CASE WHEN e.cte_type <> 'TRANSFORMATION' AND i.item_role = 'SCRAP'  THEN i.qty_kg END), 0.000)::NUMERIC(12,3)
            AS fg_scrap_kg
    FROM canonical.can_cte_event_items i
    JOIN canonical.can_cte_events e
      ON e.event_id = i.event_id
    WHERE i.batch_uid IS NOT NULL
    GROUP BY i.batch_uid
),
fg_calc AS (
    SELECT
        b.batch_uid,
        b.matnr,
        m.maktx                                                                     AS product_name,
        b.gtin_14,
        b.batch_ai10,
        b.hsdat,
        b.vfdat,
        b.retention_until_date,
        b.moisture_pct,
        b.qa_status,
        b.recall_status,
        COALESCE(mv.produced_101_kg, 0.000)::NUMERIC(12,3)                          AS produced_101_kg,
        COALESCE(mv.shipped_601_kg,  0.000)::NUMERIC(12,3)                          AS shipped_601_kg,
        COALESCE(mv.fg_scrap_kg,     0.000)::NUMERIC(12,3)                          AS fg_scrap_kg,
        (COALESCE(mv.produced_101_kg, 0.000)
         - COALESCE(mv.shipped_601_kg, 0.000)
         - COALESCE(mv.fg_scrap_kg, 0.000))::NUMERIC(12,3)                          AS on_hand_sl02_kg
    FROM canonical.can_batches b
    LEFT JOIN staging.stg_mara m
      ON m.matnr = b.matnr
    LEFT JOIN fg_movements mv
      ON mv.batch_uid = b.batch_uid
    WHERE b.mtart = 'FERT'
)
SELECT
    batch_uid,
    matnr,
    product_name,
    gtin_14,
    batch_ai10,
    hsdat,
    vfdat,
    retention_until_date,
    moisture_pct,
    qa_status,
    recall_status,
    produced_101_kg,
    shipped_601_kg,
    fg_scrap_kg,
    on_hand_sl02_kg,
    (shipped_601_kg + fg_scrap_kg + on_hand_sl02_kg)::NUMERIC(12,3)                 AS accounted_total_kg,
    (produced_101_kg - (shipped_601_kg + fg_scrap_kg + on_hand_sl02_kg))::NUMERIC(12,3)
                                                                                    AS variance_kg,
    (ABS(produced_101_kg - (shipped_601_kg + fg_scrap_kg + on_hand_sl02_kg)) <= 0.001
     AND on_hand_sl02_kg >= 0)                                                      AS is_balanced
FROM fg_calc;

COMMENT ON VIEW canonical.v_mass_balance_finished_goods IS
    'Stage 2 Finished Goods Mass Balance per FERT batch: Produced (101) = Shipped (601) + On-Hand SL02 + FG Scrap.';

-- =============================================================================
-- 5. canonical.v_forward_trace_recall
--    Forward Trace & Mock Recall Scope (Raw -> FG -> SL02 On-Hand + Customer / SSCC)
-- =============================================================================
CREATE VIEW canonical.v_forward_trace_recall AS
SELECT
    rm.batch_uid                    AS rm_batch_uid,
    rm.matnr                        AS rm_matnr,
    m_rm.maktx                      AS rm_material_name,
    rm.batch_ai10                   AS rm_batch_ai10,
    rm.puc_code                     AS rm_puc_code,
    rm.cert_std                     AS rm_cert_std,
    r.hop_depth,
    r.direct_aufnr                  AS aufnr,
    r.cumulative_ratio              AS allocation_ratio,
    r.path_display,
    fg.batch_uid                    AS fg_batch_uid,
    fg.matnr                        AS fg_matnr,
    fg_mb.product_name              AS fg_product_name,
    fg.gtin_14                      AS fg_gtin_14,
    fg.batch_ai10                   AS fg_batch_ai10,
    fg.hsdat                        AS fg_hsdat,
    fg.vfdat                        AS fg_vfdat,
    fg.retention_until_date         AS fg_retention_until_date,
    fg.recall_status                AS fg_recall_status,
    CASE
        WHEN fg_mb.shipped_601_kg <= 0 THEN 'IN_STOCK_SL02'
        WHEN fg_mb.on_hand_sl02_kg > 0 THEN 'PARTIALLY_SHIPPED'
        ELSE 'FULLY_SHIPPED'
    END                             AS dispatch_status,
    -- Batch-level totals (kept strictly distinct from pallet/HU-level shipped qty for Power BI DAX)
    fg_mb.produced_101_kg           AS batch_produced_kg,
    fg_mb.shipped_601_kg            AS batch_total_shipped_kg,
    fg_mb.on_hand_sl02_kg           AS batch_on_hand_sl02_kg,
    -- Pallet / Customer-level dispatch details (LEFT JOIN preserves unsold SL02 inventory)
    hu.vbeln,
    hu.sscc_18,
    hu.carton_gtin_14,
    COALESCE(hu.carton_qty, 0.000)::NUMERIC(12,3)       AS carton_qty,
    COALESCE(hu.net_weight_kg, 0.000)::NUMERIC(12,3)    AS hu_shipped_kg,
    xp.partner_code                 AS customer_code,
    bp.partner_name                 AS customer_name,
    hu.customer_gln,
    bp.region                       AS customer_region
FROM canonical.v_batch_genealogy_recursive r
JOIN canonical.can_batches rm
  ON rm.batch_uid = r.ancestor_batch_uid
 AND rm.mtart = 'ROH'
JOIN canonical.can_batches fg
  ON fg.batch_uid = r.descendant_batch_uid
 AND fg.mtart = 'FERT'
JOIN canonical.v_mass_balance_finished_goods fg_mb
  ON fg_mb.batch_uid = fg.batch_uid
LEFT JOIN staging.stg_mara m_rm
  ON m_rm.matnr = rm.matnr
LEFT JOIN canonical.can_handling_units hu
  ON hu.batch_uid = fg.batch_uid
LEFT JOIN governance.xref_partner_gln xp
  ON xp.gln_13 = hu.customer_gln
 AND xp.partner_type = 'CUSTOMER'
LEFT JOIN staging.stg_bp bp
  ON bp.partner_code = xp.partner_code
 AND bp.partner_type = 'CUSTOMER';

COMMENT ON VIEW canonical.v_forward_trace_recall IS
    'Forward recall simulation view (UC-04 & Power BI Page 3): preserves unsold SL02 stock via LEFT JOIN to can_handling_units and isolates batch-level vs HU-level quantities.';

-- =============================================================================
-- 6. governance.v_dq_health_summary & governance.v_mdg_kpi_snapshot
--    Master Data & DQ Gate Health Analytics (Power BI Pages 1 & 2)
-- =============================================================================
CREATE VIEW governance.v_dq_health_summary AS
SELECT
    rule_id,
    severity,
    source_table,
    resolved_flag,
    COUNT(*)::BIGINT    AS exception_count,
    MIN(detected_at)    AS first_detected_at,
    MAX(detected_at)    AS latest_detected_at
FROM governance.dq_exceptions
GROUP BY rule_id, severity, source_table, resolved_flag;

COMMENT ON VIEW governance.v_dq_health_summary IS
    'Aggregated DQ Gate exception counts by rule_id, severity, source_table, and resolution status for Power BI Page 1.';

CREATE VIEW governance.v_mdg_kpi_snapshot AS
SELECT
    (SELECT COUNT(*)::BIGINT FROM governance.xref_material_gtin WHERE is_valid_mod10 = TRUE)
        AS total_valid_gtins,
    (SELECT COUNT(*)::BIGINT FROM governance.xref_location_gln)
        AS total_valid_location_glns,
    (SELECT COUNT(*)::BIGINT FROM governance.xref_partner_gln)
        AS total_valid_partner_glns,
    (SELECT COUNT(*)::BIGINT FROM canonical.can_batches)
        AS total_clean_batches,
    (SELECT COUNT(*)::BIGINT FROM canonical.can_cte_events)
        AS total_cte_events,
    (SELECT COUNT(*)::BIGINT FROM governance.dq_exceptions WHERE severity = 'CRITICAL' AND resolved_flag = FALSE)
        AS open_critical_exceptions,
    (SELECT COUNT(*)::BIGINT FROM canonical.v_mass_balance_production WHERE is_balanced = TRUE)
        AS balanced_orders_count,
    (SELECT COUNT(*)::BIGINT FROM canonical.v_mass_balance_production)
        AS total_orders_count,
    (SELECT COUNT(*)::BIGINT FROM canonical.v_mass_balance_finished_goods WHERE is_balanced = TRUE)
        AS balanced_fg_batches_count,
    (SELECT COUNT(*)::BIGINT FROM canonical.v_mass_balance_finished_goods)
        AS total_fg_batches_count;

COMMENT ON VIEW governance.v_mdg_kpi_snapshot IS
    'Single-row MDG, Traceability & Mass Balance KPI snapshot for instant Power BI KPI card consumption.';
