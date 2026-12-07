-- =============================================================================
-- SAP-to-Vietnam Traceability Bridge
-- File: sql/schema_staging.sql
-- Purpose: Source ERP Staging Layer (PostgreSQL 16) — 12 SAP S/4HANA-style tables
-- Architecture Rule:
--   * Logical references ONLY (NO Physical Foreign Keys, NO strict DQ CHECKs)
--     so that 100% of dirty test datasets (data/raw_dirty/) can land cleanly
--     before being quarantined by src/dq/dq_validator.py into governance.dq_exceptions.
--   * Idempotent reset via DROP SCHEMA IF EXISTS staging CASCADE.
-- =============================================================================

DROP SCHEMA IF EXISTS staging CASCADE;
CREATE SCHEMA staging;

COMMENT ON SCHEMA staging IS
    'Layer 1 (Landing Zone): 12 SAP S/4HANA-style staging tables. Logical references only (no Physical FK) to accept raw_dirty/ before DQ Gate.';

-- -----------------------------------------------------------------------------
-- 1. staging.stg_mara — Material Master (SAP MARA / MAKT)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_mara (
    matnr   VARCHAR(40)     NOT NULL,
    maktx   VARCHAR(200)    NOT NULL,
    mtart   VARCHAR(10)     NOT NULL,
    meins   VARCHAR(10)     NOT NULL,
    xchpf   BOOLEAN         NOT NULL,
    ntgew   NUMERIC(12,3)   NOT NULL,
    gewei   VARCHAR(10)     NOT NULL,
    CONSTRAINT pk_stg_mara PRIMARY KEY (matnr)
);

COMMENT ON TABLE  staging.stg_mara IS 'SAP MARA/MAKT staging: Material Master (2 ROH fresh dragon fruit + 4 FERT dried SKUs).';
COMMENT ON COLUMN staging.stg_mara.matnr IS 'SAP MARA-MATNR: Internal material number.';
COMMENT ON COLUMN staging.stg_mara.mtart IS 'SAP MARA-MTART: Material type (ROH = GTIN exempt; FERT = GTIN mandatory).';
COMMENT ON COLUMN staging.stg_mara.ntgew IS 'SAP MARA-NTGEW: Net weight per base unit (KG) used for Mass Balance conversion.';

-- -----------------------------------------------------------------------------
-- 2. staging.stg_marm — Units of Measure Conversion (SAP MARM)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_marm (
    matnr   VARCHAR(40)     NOT NULL,
    meinh   VARCHAR(10)     NOT NULL,
    umrez   NUMERIC(12,3)   NOT NULL,
    umren   NUMERIC(12,3)   NOT NULL,
    CONSTRAINT pk_stg_marm PRIMARY KEY (matnr, meinh)
);

COMMENT ON TABLE  staging.stg_marm IS 'SAP MARM staging: Alternative Units of Measure conversions (PAC = 1/1, CS = 20/1).';
COMMENT ON COLUMN staging.stg_marm.meinh IS 'SAP MARM-MEINH: Packaging UoM (PAC = retail pouch, CS = carton of 20 pouches).';

-- -----------------------------------------------------------------------------
-- 3. staging.stg_mean — Material GTIN / EAN (SAP MEAN)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_mean (
    matnr           VARCHAR(40) NOT NULL,
    meinh           VARCHAR(10) NOT NULL,
    lfnum           VARCHAR(5)  NOT NULL,
    ean11           VARCHAR(18) NULL,       -- Intentionally nullable to test DQ-01 (missing GTIN on FERT)
    eantp           VARCHAR(5)  NULL,       -- HE (GTIN-13) / IC (GTIN-14)
    is_main_gtin    BOOLEAN     NOT NULL,
    CONSTRAINT pk_stg_mean PRIMARY KEY (matnr, meinh, lfnum)
);

COMMENT ON TABLE  staging.stg_mean IS 'SAP MEAN staging: GTIN-13 (PAC) and GTIN-14 (CS) Master Data. Soft constraints allow raw_dirty/ DQ-01..DQ-03 tests.';
COMMENT ON COLUMN staging.stg_mean.ean11 IS 'SAP MEAN-EAN11: Raw GTIN string (nullable/unvalidated in staging for DQ Gate).';

-- -----------------------------------------------------------------------------
-- 4. staging.stg_locations — Plant & Storage Locations (SAP T001W / T001L)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_locations (
    werks       VARCHAR(10)     NOT NULL,
    lgort       VARCHAR(10)     NOT NULL,   -- Empty string '' denotes Plant-level VN01
    loc_name    VARCHAR(200)    NOT NULL,
    loc_type    VARCHAR(20)     NOT NULL,   -- PLANT / SLOC
    address     VARCHAR(300)    NOT NULL,
    CONSTRAINT pk_stg_locations PRIMARY KEY (werks, lgort)
);

COMMENT ON TABLE staging.stg_locations IS 'SAP T001W/T001L staging: Plant VN01 and Storage Locations SL01 (Receiving/Pre-processing) & SL02 (Drying/HACCP FG) at Thuan My, Tay Ninh (former Long An).';

-- -----------------------------------------------------------------------------
-- 5. staging.stg_bp — Business Partners: Suppliers & Customers (SAP LFA1/KNA1)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_bp (
    partner_code    VARCHAR(20)     NOT NULL,
    partner_type    VARCHAR(20)     NOT NULL,   -- SUPPLIER / CUSTOMER
    partner_name    VARCHAR(200)    NOT NULL,
    region          VARCHAR(100)    NOT NULL,
    address         VARCHAR(300)    NOT NULL,
    CONSTRAINT pk_stg_bp PRIMARY KEY (partner_code, partner_type)
);

COMMENT ON TABLE staging.stg_bp IS 'SAP LFA1/KNA1/BUT000 staging: 3 Tay Ninh (former Long An) farm cooperatives (SUP-LA-001..003) and 4 distributors (CUS-VN-001..004).';

-- -----------------------------------------------------------------------------
-- 6. staging.stg_mch1 — Batch Master (SAP MCH1 / MCHA)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_mch1 (
    matnr   VARCHAR(40) NOT NULL,
    werks   VARCHAR(10) NOT NULL,
    charg   VARCHAR(30) NOT NULL,   -- Allows > 20 chars / special chars to test DQ-05 (GS1 AI 10)
    hsdat   DATE        NOT NULL,
    vfdat   DATE        NOT NULL,   -- Soft in staging (no CHECK vfdat > hsdat) to test DQ-06
    lifnr   VARCHAR(20) NULL,
    licha   VARCHAR(30) NULL,
    CONSTRAINT pk_stg_mch1 PRIMARY KEY (matnr, charg)
);

COMMENT ON TABLE  staging.stg_mch1 IS 'SAP MCH1/MCHA staging: Raw and Finished Batches. Allows invalid AI 10 / date anomalies for DQ-05 & DQ-06 tests.';
COMMENT ON COLUMN staging.stg_mch1.charg IS 'SAP MCH1-CHARG: Batch number (VARCHAR(30) in staging to capture >20 char violations).';

-- -----------------------------------------------------------------------------
-- 7. staging.stg_batch_qa — QA & Batch Classification (SAP AUSP / QA32)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_batch_qa (
    matnr           VARCHAR(40)     NOT NULL,
    charg           VARCHAR(30)     NOT NULL,
    qa_date         DATE            NOT NULL,   -- Soft in staging to test DQ-06 (qa_date < gr_date)
    qa_status       VARCHAR(20)     NOT NULL,   -- PASSED / FAILED / PENDING
    puc_code        VARCHAR(30)     NULL,       -- Z_PUC_CODE (Planting Unit Code)
    cert_std        VARCHAR(30)     NULL,       -- Z_CERT_STD (VietGAP / GlobalGAP)
    moisture_pct    NUMERIC(5,2)    NULL,       -- Z_MOISTURE_PCT (< 15% for dried FG)
    brix_deg        NUMERIC(5,2)    NULL,       -- Z_BRIX_DEG (fresh fruit sweetness)
    CONSTRAINT pk_stg_batch_qa PRIMARY KEY (matnr, charg)
);

COMMENT ON TABLE  staging.stg_batch_qa IS 'SAP AUSP/QA32 staging (API_BATCH_SRV & API_CLFN_BATCH_SRV): QA inspection status and agricultural characteristics.';
COMMENT ON COLUMN staging.stg_batch_qa.puc_code IS 'Z_PUC_CODE: Official Vietnam Planting Unit Code (Ma so vung trong).';
COMMENT ON COLUMN staging.stg_batch_qa.moisture_pct IS 'Z_MOISTURE_PCT: Post-drying moisture percentage (must be < 15.0% for FG release).';

-- -----------------------------------------------------------------------------
-- 8. staging.stg_ekko — Purchase Order Header (SAP EKKO / EKPO)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_ekko (
    ebeln           VARCHAR(20)     NOT NULL,
    lifnr           VARCHAR(20)     NOT NULL,
    po_date         DATE            NOT NULL,
    unit_price_vnd  NUMERIC(14,2)   NOT NULL,
    CONSTRAINT pk_stg_ekko PRIMARY KEY (ebeln)
);

COMMENT ON TABLE  staging.stg_ekko IS 'SAP EKKO/EKPO staging: Raw material purchase orders.';
COMMENT ON COLUMN staging.stg_ekko.unit_price_vnd IS '[RESTRICTED] Commercially sensitive raw material purchase price (VND). Strictly blacklisted from all external TXNG/VNPC/E-Label APIs.';

-- -----------------------------------------------------------------------------
-- 9. staging.stg_afko — Production Order Header (SAP AFKO)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_afko (
    aufnr               VARCHAR(20)     NOT NULL,   -- Standard SAP numeric format e.g. 10000451
    werks               VARCHAR(10)     NOT NULL,
    lgort               VARCHAR(10)     NOT NULL,
    order_date          DATE            NOT NULL,
    planned_output_kg   NUMERIC(12,3)   NOT NULL,
    process_loss_kg     NUMERIC(12,3)   NOT NULL,   -- Moisture evaporation loss during heat-pump drying
    order_status        VARCHAR(20)     NOT NULL,   -- TECO / REL
    CONSTRAINT pk_stg_afko PRIMARY KEY (aufnr)
);

COMMENT ON TABLE  staging.stg_afko IS 'SAP AFKO staging: Single Production Order encapsulating 11-operation drying routing at SL02.';
COMMENT ON COLUMN staging.stg_afko.process_loss_kg IS 'Order-level moisture evaporation loss (KG) recorded for Mass Balance reconciliation alongside physical scrap (Mvt 551).';

-- -----------------------------------------------------------------------------
-- 10. staging.stg_matdoc — Material Documents (SAP MATDOC)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_matdoc (
    mblnr   VARCHAR(20)     NOT NULL,
    mjahr   CHAR(4)         NOT NULL,
    zeile   VARCHAR(4)      NOT NULL,
    budat   DATE            NOT NULL,
    bldat   DATE            NOT NULL,
    bwart   CHAR(3)         NOT NULL,   -- 101, 311, 261, 551, 601
    matnr   VARCHAR(40)     NOT NULL,
    werks   VARCHAR(10)     NOT NULL,
    lgort   VARCHAR(10)     NULL,       -- Intentionally nullable to test DQ-04 (missing location GLN)
    umlgo   VARCHAR(10)     NULL,       -- Receiving SLoc for Mvt 311 (SL01 -> SL02)
    charg   VARCHAR(30)     NULL,       -- Intentionally nullable to test DQ-08 (missing batch on 261)
    erfmg   NUMERIC(12,3)   NOT NULL,   -- NO CHECK (erfmg > 0) in staging to test DQ-07 (negative qty)
    erfme   VARCHAR(10)     NOT NULL,
    ebeln   VARCHAR(20)     NULL,
    aufnr   VARCHAR(20)     NULL,
    vbeln   VARCHAR(20)     NULL,
    lifnr   VARCHAR(20)     NULL,
    kunnr   VARCHAR(20)     NULL,
    CONSTRAINT pk_stg_matdoc PRIMARY KEY (mblnr, mjahr, zeile)
);

COMMENT ON TABLE  staging.stg_matdoc IS 'SAP MATDOC staging: Goods Movements (101 GR, 311 Transfer SL01->SL02, 261 GI Prod, 551 Scrap, 601 GI Delivery). No CHECK on erfmg to allow raw_dirty/ testing.';
COMMENT ON COLUMN staging.stg_matdoc.bwart IS 'SAP Movement Type: 101, 311, 261, 551, 601.';
COMMENT ON COLUMN staging.stg_matdoc.erfmg IS 'Transaction quantity in entry UoM (allows <= 0 in staging for DQ-07 verification).';

-- -----------------------------------------------------------------------------
-- 11. staging.stg_likp — Outbound Delivery Header (SAP LIKP / LIPS)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_likp (
    vbeln               VARCHAR(20)     NOT NULL,
    kunnr               VARCHAR(20)     NOT NULL,
    delivery_date       DATE            NOT NULL,
    werks               VARCHAR(10)     NOT NULL,
    lgort               VARCHAR(10)     NOT NULL,
    contract_value_vnd  NUMERIC(16,2)   NOT NULL,
    CONSTRAINT pk_stg_likp PRIMARY KEY (vbeln)
);

COMMENT ON TABLE  staging.stg_likp IS 'SAP LIKP/LIPS staging: Outbound deliveries from SL02 to 4 B2B customers.';
COMMENT ON COLUMN staging.stg_likp.contract_value_vnd IS '[RESTRICTED] Commercially sensitive B2B sales contract value (VND). Strictly blacklisted from all external TXNG/VNPC/E-Label APIs.';

-- -----------------------------------------------------------------------------
-- 12. staging.stg_handling_unit — Handling Unit Pallets (SAP VEKP / VEPO)
-- -----------------------------------------------------------------------------
CREATE TABLE staging.stg_handling_unit (
    exidv_sscc      VARCHAR(25)     NOT NULL,   -- VARCHAR(25) in staging to catch invalid SSCC length/format in DQ-02; canonical locks CHAR(18)
    matnr           VARCHAR(40)     NOT NULL,
    charg           VARCHAR(30)     NOT NULL,
    vbeln           VARCHAR(20)     NOT NULL,
    pack_uom        VARCHAR(10)     NOT NULL,
    pack_qty        NUMERIC(12,3)   NOT NULL,
    net_weight_kg   NUMERIC(12,3)   NOT NULL,
    packing_ts      TIMESTAMPTZ     NOT NULL,
    CONSTRAINT pk_stg_handling_unit PRIMARY KEY (exidv_sscc, matnr, charg)
);

COMMENT ON TABLE  staging.stg_handling_unit IS 'SAP VEKP/VEPO staging: Transactional pallet Handling Units (SSCC-18). Composite PK (exidv_sscc, matnr, charg) supports mixed-SKU/mixed-batch pallets.';
COMMENT ON COLUMN staging.stg_handling_unit.exidv_sscc IS 'SAP VEKP-EXIDV: Dynamic pallet SSCC-18 (VARCHAR(25) in staging for DQ-02 validation; CHAR(18) in canonical).';

-- -----------------------------------------------------------------------------
-- Staging Lookup Indexes (supporting fast DQ Gate scans in Phase 4)
-- -----------------------------------------------------------------------------
CREATE INDEX idx_stg_matdoc_aufnr_bwart ON staging.stg_matdoc (aufnr, bwart);
CREATE INDEX idx_stg_matdoc_matnr_charg ON staging.stg_matdoc (matnr, charg);
CREATE INDEX idx_stg_mean_ean11         ON staging.stg_mean (ean11);
