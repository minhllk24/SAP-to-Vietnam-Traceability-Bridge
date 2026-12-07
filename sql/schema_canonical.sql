-- =============================================================================
-- SAP-to-Vietnam Traceability Bridge
-- File: sql/schema_canonical.sql
-- Purpose: Clean Core Governance, Canonical Traceability & Integration Schemas
--          (PostgreSQL 16 — 3 schemas, 11 tables)
-- Architecture Rules:
--   * Strict Physical Foreign Keys, UNIQUE, and GS1 / Decree 37 CHECK constraints.
--   * Fixed-width CHAR(14) GTIN-14, CHAR(13) GLN-13, CHAR(18) SSCC-18 to preserve
--     leading zeros across PostgreSQL, Python/FastAPI, and Power BI.
--   * Anti-Double-Counting: Mass Balance SSOT = canonical.can_cte_event_items;
--     N-N Graph Edges = canonical.can_batch_genealogy with allocation_ratio.
--   * Idempotent reset via DROP SCHEMA IF EXISTS integration, canonical, governance CASCADE.
-- =============================================================================

DROP SCHEMA IF EXISTS integration, canonical, governance CASCADE;

CREATE SCHEMA governance;
CREATE SCHEMA canonical;
CREATE SCHEMA integration;

COMMENT ON SCHEMA governance  IS 'Layer 2 (MDG & DQ Gate): Cross-reference tables (GTIN-14, GLN-13) and dq_exceptions quarantine log.';
COMMENT ON SCHEMA canonical   IS 'Layer 3 (Clean Core SSOT): Normalized GS1/TCVN 12850 batches, 5 CTE types, N-N Batch Genealogy, and SSCC Handling Units.';
COMMENT ON SCHEMA integration IS 'Layer 4 (Resilience & Audit): HTTP 503 Retry Queue and append-only Audit Trail (>= 12 months post-HSD per Decree 37 Art. 52).';

-- =============================================================================
-- SCHEMA 1: governance (4 tables)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. governance.xref_material_gtin
-- -----------------------------------------------------------------------------
CREATE TABLE governance.xref_material_gtin (
    matnr           VARCHAR(40) NOT NULL,
    meinh           VARCHAR(10) NOT NULL,
    gtin_14         CHAR(14)    NOT NULL,
    gtin_type       VARCHAR(10) NOT NULL,
    is_valid_mod10  BOOLEAN     NOT NULL,
    CONSTRAINT pk_xref_material_gtin    PRIMARY KEY (matnr, meinh),
    CONSTRAINT uq_xref_material_gtin    UNIQUE (gtin_14),
    CONSTRAINT chk_xref_gtin_digits     CHECK (gtin_14 ~ '^\d{14}$'),
    CONSTRAINT chk_xref_gtin_type       CHECK (gtin_type IN ('GTIN-13', 'GTIN-14')),
    CONSTRAINT chk_xref_gtin_mod10      CHECK (is_valid_mod10 = TRUE)
);

COMMENT ON TABLE  governance.xref_material_gtin IS 'SAP Material/UoM (FERT only) to normalized 14-char GS1 GTIN cross-reference.';
COMMENT ON COLUMN governance.xref_material_gtin.gtin_14 IS 'Left-padded 14-digit GTIN string (CHAR(14)) preserving leading zero for GTIN-13.';

-- -----------------------------------------------------------------------------
-- 2. governance.xref_location_gln
-- -----------------------------------------------------------------------------
CREATE TABLE governance.xref_location_gln (
    werks   VARCHAR(10) NOT NULL,
    lgort   VARCHAR(10) NOT NULL,
    gln_13  CHAR(13)    NOT NULL,
    CONSTRAINT pk_xref_location_gln PRIMARY KEY (werks, lgort),
    CONSTRAINT uq_xref_location_gln UNIQUE (gln_13),
    CONSTRAINT chk_xref_loc_gln     CHECK (gln_13 ~ '^\d{13}$')
);

COMMENT ON TABLE governance.xref_location_gln IS 'SAP Plant (VN01) and Storage Locations (SL01, SL02) to GS1 GLN-13 cross-reference.';

-- -----------------------------------------------------------------------------
-- 3. governance.xref_partner_gln
-- -----------------------------------------------------------------------------
CREATE TABLE governance.xref_partner_gln (
    partner_type    VARCHAR(20) NOT NULL,
    partner_code    VARCHAR(20) NOT NULL,
    gln_13          CHAR(13)    NOT NULL,
    CONSTRAINT pk_xref_partner_gln      PRIMARY KEY (partner_type, partner_code),
    CONSTRAINT uq_xref_partner_gln      UNIQUE (gln_13),
    CONSTRAINT chk_xref_partner_type    CHECK (partner_type IN ('SUPPLIER', 'CUSTOMER')),
    CONSTRAINT chk_xref_partner_gln     CHECK (gln_13 ~ '^\d{13}$')
);

COMMENT ON TABLE governance.xref_partner_gln IS 'SAP Suppliers (SUP-LA-001..003) and Customers (CUS-VN-001..004) to GS1 GLN-13 cross-reference.';

-- -----------------------------------------------------------------------------
-- 4. governance.dq_exceptions
-- -----------------------------------------------------------------------------
CREATE TABLE governance.dq_exceptions (
    exception_id    BIGSERIAL       NOT NULL,
    run_id          UUID            NOT NULL,
    rule_id         VARCHAR(20)     NOT NULL,
    severity        VARCHAR(15)     NOT NULL,
    source_table    VARCHAR(60)     NOT NULL,
    record_key      VARCHAR(120)    NOT NULL,
    field_name      VARCHAR(60)     NOT NULL,
    bad_value       TEXT            NULL,
    error_message   TEXT            NOT NULL,
    detected_at     TIMESTAMPTZ     NOT NULL DEFAULT now(),
    resolved_flag   BOOLEAN         NOT NULL DEFAULT FALSE,
    CONSTRAINT pk_dq_exceptions         PRIMARY KEY (exception_id),
    CONSTRAINT chk_dq_severity          CHECK (severity IN ('CRITICAL', 'WARNING'))
);

COMMENT ON TABLE governance.dq_exceptions IS 'MDG Data Quality Gate exception log capturing 100% blocked records from staging (DQ-01..DQ-10).';

-- =============================================================================
-- SCHEMA 2: canonical (5 tables)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 5. canonical.can_batches
-- -----------------------------------------------------------------------------
CREATE TABLE canonical.can_batches (
    batch_uid               VARCHAR(80)     NOT NULL,
    matnr                   VARCHAR(40)     NOT NULL,
    gtin_14                 CHAR(14)        NULL,
    batch_ai10              VARCHAR(20)     NOT NULL,
    mtart                   VARCHAR(10)     NOT NULL,
    hsdat                   DATE            NOT NULL,
    vfdat                   DATE            NOT NULL,
    retention_until_date    DATE            NOT NULL,
    puc_code                VARCHAR(30)     NULL,
    cert_std                VARCHAR(30)     NULL,
    moisture_pct            NUMERIC(5,2)    NULL,
    qa_status               VARCHAR(20)     NOT NULL,
    recall_status           VARCHAR(20)     NOT NULL DEFAULT 'ACTIVE',
    recall_reason           TEXT            NULL,
    CONSTRAINT pk_can_batches               PRIMARY KEY (batch_uid),
    CONSTRAINT fk_can_batches_gtin          FOREIGN KEY (gtin_14)
                                                REFERENCES governance.xref_material_gtin (gtin_14),
    CONSTRAINT chk_can_batches_mtart        CHECK (mtart IN ('ROH', 'FERT')),
    CONSTRAINT chk_can_batches_gtin_rule    CHECK (
                                                (mtart = 'ROH'  AND gtin_14 IS NULL)
                                             OR (mtart = 'FERT' AND gtin_14 IS NOT NULL)
                                            ),
    CONSTRAINT chk_can_batches_ai10         CHECK (batch_ai10 ~ '^[A-Za-z0-9-]+$'),
    CONSTRAINT chk_can_batches_dates        CHECK (vfdat > hsdat),
    CONSTRAINT chk_can_batches_retention    CHECK (retention_until_date >= (vfdat + INTERVAL '12 months')::DATE),
    CONSTRAINT chk_can_batches_qa_status    CHECK (qa_status IN ('PASSED', 'FAILED', 'PENDING')),
    CONSTRAINT chk_can_batches_recall       CHECK (recall_status IN ('ACTIVE', 'RECALLED'))
);

COMMENT ON TABLE  canonical.can_batches IS 'Normalized Raw & Finished Batches enforcing GS1 AI (10), ROH/FERT GTIN policy, Decree 37 retention (>= HSD + 12m), and recall flags.';
COMMENT ON COLUMN canonical.can_batches.retention_until_date IS 'Mandatory minimum retention date (>= vfdat + 12 months per Decree 37/2026 Art. 52).';

-- -----------------------------------------------------------------------------
-- 6. canonical.can_cte_events
-- -----------------------------------------------------------------------------
CREATE TABLE canonical.can_cte_events (
    event_id                VARCHAR(64)     NOT NULL,
    idempotency_key         VARCHAR(128)    NOT NULL,
    cte_type                VARCHAR(30)     NOT NULL,
    event_ts                TIMESTAMPTZ     NOT NULL,
    location_gln            CHAR(13)        NOT NULL,
    partner_gln             CHAR(13)        NULL,
    sap_doc_type            VARCHAR(20)     NOT NULL,
    sap_doc_ref             VARCHAR(40)     NOT NULL,
    sap_bwart               VARCHAR(15)     NULL,
    retention_until_date    DATE            NOT NULL,
    CONSTRAINT pk_can_cte_events            PRIMARY KEY (event_id),
    CONSTRAINT uq_can_cte_idempotency       UNIQUE (idempotency_key),
    CONSTRAINT chk_can_cte_type             CHECK (cte_type IN (
                                                'RECEIVING',
                                                'QA_OBSERVATION',
                                                'TRANSFORMATION',
                                                'PACKING_TRANSFER',
                                                'SHIPPING'
                                            )),
    CONSTRAINT fk_can_cte_location_gln      FOREIGN KEY (location_gln)
                                                REFERENCES governance.xref_location_gln (gln_13),
    CONSTRAINT fk_can_cte_partner_gln       FOREIGN KEY (partner_gln)
                                                REFERENCES governance.xref_partner_gln (gln_13)
);

COMMENT ON TABLE canonical.can_cte_events IS 'TCVN 12850 Critical Tracking Event (CTE) headers carrying 5W KDE metadata and deterministic idempotency keys.';

-- -----------------------------------------------------------------------------
-- 7. canonical.can_cte_event_items (Mass Balance Single Source of Truth)
-- -----------------------------------------------------------------------------
CREATE TABLE canonical.can_cte_event_items (
    item_id     BIGSERIAL       NOT NULL,
    event_id    VARCHAR(64)     NOT NULL,
    item_role   VARCHAR(20)     NOT NULL,
    batch_uid   VARCHAR(80)     NULL,
    gtin_14     CHAR(14)        NULL,
    sscc_18     CHAR(18)        NULL,
    qty_entry   NUMERIC(12,3)   NOT NULL,
    uom_entry   VARCHAR(10)     NOT NULL,
    qty_kg      NUMERIC(12,3)   NOT NULL,
    CONSTRAINT pk_can_cte_event_items       PRIMARY KEY (item_id),
    CONSTRAINT fk_can_items_event           FOREIGN KEY (event_id)
                                                REFERENCES canonical.can_cte_events (event_id),
    CONSTRAINT fk_can_items_batch           FOREIGN KEY (batch_uid)
                                                REFERENCES canonical.can_batches (batch_uid),
    CONSTRAINT chk_can_items_role           CHECK (item_role IN (
                                                'INPUT',
                                                'OUTPUT',
                                                'SCRAP',
                                                'PROCESS_LOSS',
                                                'MOVED',
                                                'SHIPPED'
                                            )),
    CONSTRAINT chk_can_items_loss_batch     CHECK (
                                                (item_role = 'PROCESS_LOSS'  AND batch_uid IS NULL)
                                             OR (item_role <> 'PROCESS_LOSS' AND batch_uid IS NOT NULL)
                                            ),
    CONSTRAINT chk_can_items_qty            CHECK (qty_entry > 0 AND qty_kg > 0),
    CONSTRAINT chk_can_items_gtin           CHECK (gtin_14 IS NULL OR gtin_14 ~ '^\d{14}$'),
    CONSTRAINT chk_can_items_sscc           CHECK (sscc_18 IS NULL OR sscc_18 ~ '^\d{18}$')
);

COMMENT ON TABLE canonical.can_cte_event_items IS 'Anti-Double-Counting Mass Balance SSOT: each INPUT, OUTPUT, SCRAP, and order-level PROCESS_LOSS (batch_uid NULL) appears exactly once.';

-- -----------------------------------------------------------------------------
-- 8. canonical.can_batch_genealogy (N-N Directed Graph for WITH RECURSIVE)
-- -----------------------------------------------------------------------------
CREATE TABLE canonical.can_batch_genealogy (
    edge_id                     BIGSERIAL       NOT NULL,
    parent_batch_uid            VARCHAR(80)     NOT NULL,
    child_batch_uid             VARCHAR(80)     NOT NULL,
    aufnr                       VARCHAR(20)     NOT NULL,
    event_id                    VARCHAR(64)     NOT NULL,
    allocation_ratio            NUMERIC(7,6)    NOT NULL,
    allocated_input_kg          NUMERIC(12,3)   NOT NULL,
    allocated_output_kg         NUMERIC(12,3)   NOT NULL,
    allocated_scrap_kg          NUMERIC(12,3)   NOT NULL,
    allocated_process_loss_kg   NUMERIC(12,3)   NOT NULL,
    CONSTRAINT pk_can_batch_genealogy       PRIMARY KEY (edge_id),
    CONSTRAINT fk_can_gen_parent            FOREIGN KEY (parent_batch_uid)
                                                REFERENCES canonical.can_batches (batch_uid),
    CONSTRAINT fk_can_gen_child             FOREIGN KEY (child_batch_uid)
                                                REFERENCES canonical.can_batches (batch_uid),
    CONSTRAINT fk_can_gen_event             FOREIGN KEY (event_id)
                                                REFERENCES canonical.can_cte_events (event_id),
    CONSTRAINT uq_can_gen_edge              UNIQUE (parent_batch_uid, child_batch_uid, aufnr),
    CONSTRAINT chk_can_gen_no_self_loop     CHECK (parent_batch_uid <> child_batch_uid),
    CONSTRAINT chk_can_gen_ratio            CHECK (allocation_ratio > 0 AND allocation_ratio <= 1),
    CONSTRAINT chk_can_gen_non_negative     CHECK (
                                                allocated_input_kg >= 0
                                            AND allocated_output_kg >= 0
                                            AND allocated_scrap_kg >= 0
                                            AND allocated_process_loss_kg >= 0
                                            )
);

COMMENT ON TABLE canonical.can_batch_genealogy IS 'N-N directed batch genealogy graph (Split 1->N and Merge N->1) for PostgreSQL WITH RECURSIVE queries, using linear allocation_ratio to prevent double counting.';

-- -----------------------------------------------------------------------------
-- 9. canonical.can_handling_units (SSCC-18 -> GTIN-14 -> Batch Aggregation)
-- -----------------------------------------------------------------------------
CREATE TABLE canonical.can_handling_units (
    hu_item_id      BIGSERIAL       NOT NULL,
    sscc_18         CHAR(18)        NOT NULL,
    carton_gtin_14  CHAR(14)        NOT NULL,
    batch_uid       VARCHAR(80)     NOT NULL,
    vbeln           VARCHAR(20)     NOT NULL,
    customer_gln    CHAR(13)        NOT NULL,
    carton_qty      NUMERIC(12,3)   NOT NULL,
    net_weight_kg   NUMERIC(12,3)   NOT NULL,
    CONSTRAINT pk_can_handling_units        PRIMARY KEY (hu_item_id),
    CONSTRAINT chk_can_hu_sscc              CHECK (sscc_18 ~ '^\d{18}$'),
    CONSTRAINT fk_can_hu_carton_gtin        FOREIGN KEY (carton_gtin_14)
                                                REFERENCES governance.xref_material_gtin (gtin_14),
    CONSTRAINT fk_can_hu_batch              FOREIGN KEY (batch_uid)
                                                REFERENCES canonical.can_batches (batch_uid),
    CONSTRAINT fk_can_hu_customer_gln       FOREIGN KEY (customer_gln)
                                                REFERENCES governance.xref_partner_gln (gln_13),
    CONSTRAINT chk_can_hu_qty               CHECK (carton_qty > 0 AND net_weight_kg > 0)
);

COMMENT ON TABLE canonical.can_handling_units IS 'Normalized pallet logistics aggregation linking dynamic SSCC-18 (GS1 AI 00) to Carton GTIN-14, Finished Batch, and Customer GLN-13.';

-- =============================================================================
-- SCHEMA 3: integration (2 tables)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 10. integration.int_retry_queue (HTTP 503 Failover)
-- -----------------------------------------------------------------------------
CREATE TABLE integration.int_retry_queue (
    retry_id        BIGSERIAL       NOT NULL,
    event_id        VARCHAR(64)     NOT NULL,
    target_system   VARCHAR(30)     NOT NULL,
    idempotency_key VARCHAR(128)    NOT NULL,
    payload_json    JSONB           NOT NULL,
    retry_count     INTEGER         NOT NULL DEFAULT 0,
    max_retries     INTEGER         NOT NULL DEFAULT 3,
    next_retry_at   TIMESTAMPTZ     NOT NULL,
    status          VARCHAR(20)     NOT NULL,
    last_error      TEXT            NULL,
    CONSTRAINT pk_int_retry_queue           PRIMARY KEY (retry_id),
    CONSTRAINT fk_int_retry_event           FOREIGN KEY (event_id)
                                                REFERENCES canonical.can_cte_events (event_id),
    CONSTRAINT chk_int_retry_target         CHECK (target_system IN ('VNPC', 'NATIONAL_TXNG', 'E_LABEL')),
    CONSTRAINT chk_int_retry_counts         CHECK (retry_count >= 0 AND max_retries > 0),
    CONSTRAINT chk_int_retry_status         CHECK (status IN ('PENDING', 'SUCCEEDED', 'DEAD_LETTER'))
);

COMMENT ON TABLE integration.int_retry_queue IS 'Resilient retry queue storing sanitized payloads on HTTP 503 for automated exponential-backoff replay.';

-- -----------------------------------------------------------------------------
-- 11. integration.int_audit_log (Append-Only Audit Trail >= 12m Post-HSD)
-- -----------------------------------------------------------------------------
CREATE TABLE integration.int_audit_log (
    audit_id                    BIGSERIAL       NOT NULL,
    event_id                    VARCHAR(64)     NULL,       -- Nullable for standalone Recall Alert calls
    target_system               VARCHAR(30)     NOT NULL,
    idempotency_key             VARCHAR(128)    NOT NULL,
    http_status                 INTEGER         NOT NULL,
    sync_outcome                VARCHAR(20)     NOT NULL,
    returned_uid_link           VARCHAR(255)    NULL,
    request_payload_sanitized   JSONB           NOT NULL,
    synced_at                   TIMESTAMPTZ     NOT NULL DEFAULT now(),
    retention_until_date        DATE            NOT NULL,
    CONSTRAINT pk_int_audit_log             PRIMARY KEY (audit_id),
    CONSTRAINT fk_int_audit_event           FOREIGN KEY (event_id)
                                                REFERENCES canonical.can_cte_events (event_id),
    CONSTRAINT chk_int_audit_target         CHECK (target_system IN ('VNPC', 'NATIONAL_TXNG', 'E_LABEL')),
    CONSTRAINT chk_int_audit_outcome        CHECK (sync_outcome IN ('SUCCESS', 'SKIPPED_409', 'RETRY_503', 'FAILED'))
);

COMMENT ON TABLE integration.int_audit_log IS 'Append-only integration audit trail retaining sanitized payloads, HTTP 200/201/409/503 outcomes, and GS1 Digital Link UIDs for >= 12 months post-HSD.';

-- =============================================================================
-- PERFORMANCE INDEXES (Phase 4 WITH RECURSIVE, Phase 5 Adapter, Phase 6 Power BI)
-- =============================================================================
CREATE INDEX idx_can_genealogy_parent       ON canonical.can_batch_genealogy (parent_batch_uid);
CREATE INDEX idx_can_genealogy_child        ON canonical.can_batch_genealogy (child_batch_uid);
CREATE INDEX idx_can_genealogy_aufnr        ON canonical.can_batch_genealogy (aufnr);
CREATE INDEX idx_can_items_event_role       ON canonical.can_cte_event_items (event_id, item_role);
CREATE INDEX idx_can_items_batch            ON canonical.can_cte_event_items (batch_uid);
CREATE INDEX idx_can_hu_sscc                ON canonical.can_handling_units (sscc_18);
CREATE INDEX idx_dq_exceptions_run_rule     ON governance.dq_exceptions (run_id, rule_id);
CREATE INDEX idx_int_audit_idem_target      ON integration.int_audit_log (idempotency_key, target_system);
CREATE INDEX idx_int_retry_status_next      ON integration.int_retry_queue (status, next_retry_at);
