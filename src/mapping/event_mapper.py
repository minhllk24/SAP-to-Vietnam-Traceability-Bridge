"""CTE Event Mapper & N-N Batch Genealogy Builder (TCVN 12850 / GS1 EPCIS 2.0).

Transforms verified clean staging transactions into the Clean Core canonical layer:
- canonical.can_cte_events       (33 events across all 5 CTE types)
- canonical.can_cte_event_items  (Anti-Double-Counting Mass Balance SSOT)
- canonical.can_batch_genealogy  (7 N-N edges with residual adjustment = 0.000 KG variance)
- canonical.can_handling_units   (4 SSCC-18 pallet logistics aggregations)

Enforces strict Cascading Quarantine Filtering so zero dirty staging records
leak into canonical.* regardless of whether staging was loaded in clean or dirty mode.

Usage:
    py -m src.mapping.event_mapper
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from src.db import get_db_connection
from src.dq.dq_validator import DEFAULT_GLN_REGISTRY, DQResult, run_dq_validation
from src.mapping.master_mapper import run_master_mapping

VN_TZ = timezone(timedelta(hours=7))
QTY_QUANT = Decimal("0.001")
RATIO_QUANT = Decimal("0.000001")


@dataclass(frozen=True)
class _BatchMeta:
    batch_uid: str
    matnr: str
    charg: str
    mtart: str
    gtin_14: str | None
    retention_until_date: date


@dataclass(frozen=True)
class _CleanMatdoc:
    mblnr: str
    mjahr: str
    zeile: str
    budat: date
    bwart: str
    matnr: str
    werks: str
    lgort: str
    umlgo: str | None
    charg: str
    batch_uid: str
    erfmg: Decimal
    erfme: str
    qty_kg: Decimal
    ebeln: str | None
    aufnr: str | None
    vbeln: str | None
    lifnr: str | None
    kunnr: str | None


@dataclass(frozen=True)
class _CleanHU:
    sscc_18: str
    matnr: str
    charg: str
    batch_uid: str
    vbeln: str
    pack_uom: str
    pack_qty: Decimal
    net_weight_kg: Decimal
    packing_ts: datetime
    kunnr: str
    carton_gtin_14: str


@dataclass(frozen=True)
class EventMappingSummary:
    """Summary of canonical CTE events, items, genealogy edges, and handling units."""

    dq_run_id: str
    dq_exceptions_count: int
    events_inserted: int
    events_total: int
    events_by_type: dict[str, int] = field(default_factory=dict)
    event_items_total: int = 0
    genealogy_edges_total: int = 0
    handling_units_total: int = 0


def _ts_vn(d: date, hour: int, minute: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, hour, minute, 0, tzinfo=VN_TZ)


def _to_decimal(val) -> Decimal:
    return Decimal(str(val))


def _q_kg(val: Decimal) -> Decimal:
    return val.quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def _q_ratio(val: Decimal) -> Decimal:
    return val.quantize(RATIO_QUANT, rounding=ROUND_HALF_UP)


def _load_lookups(cur):
    """Load clean cross-references, canonical batches, and UoM conversion factors."""
    cur.execute("SELECT werks, lgort, gln_13 FROM governance.xref_location_gln")
    loc_glns = {(w, l): gln for w, l, gln in cur.fetchall()}

    cur.execute("SELECT partner_type, partner_code, gln_13 FROM governance.xref_partner_gln")
    partner_glns = {(pt, pc): gln for pt, pc, gln in cur.fetchall()}

    cur.execute("SELECT matnr, meinh, gtin_14 FROM governance.xref_material_gtin")
    gtin_map = {(m, u): g for m, u, g in cur.fetchall()}

    cur.execute(
        """
        SELECT batch_uid, matnr, batch_ai10, mtart, gtin_14, retention_until_date
        FROM canonical.can_batches
        """
    )
    batches = {
        uid: _BatchMeta(uid, matnr, charg, mtart, gtin_14, ret_date)
        for uid, matnr, charg, mtart, gtin_14, ret_date in cur.fetchall()
    }

    cur.execute(
        """
        SELECT u.matnr, u.meinh, u.umrez, u.umren, m.ntgew
        FROM staging.stg_marm u
        JOIN staging.stg_mara m ON m.matnr = u.matnr
        """
    )
    uom_factors = {
        (matnr, meinh): (_to_decimal(umrez), _to_decimal(umren), _to_decimal(ntgew))
        for matnr, meinh, umrez, umren, ntgew in cur.fetchall()
    }

    return loc_glns, partner_glns, gtin_map, batches, uom_factors


def _load_clean_matdocs(
    cur,
    dq_result: DQResult,
    batches: dict[str, _BatchMeta],
    uom_factors: dict[tuple[str, str], tuple[Decimal, Decimal, Decimal]],
) -> list[_CleanMatdoc]:
    """Read staging.stg_matdoc applying strict Cascading Quarantine Filtering."""
    cur.execute(
        """
        SELECT mblnr, mjahr, zeile, budat, bwart, matnr, werks, lgort, umlgo,
               charg, erfmg, erfme, ebeln, aufnr, vbeln, lifnr, kunnr
        FROM staging.stg_matdoc
        ORDER BY budat, mblnr, mjahr, zeile
        """
    )
    clean_rows: list[_CleanMatdoc] = []
    for row in cur.fetchall():
        (
            mblnr, mjahr, zeile, budat, bwart, matnr, werks, lgort, umlgo,
            charg, erfmg, erfme, ebeln, aufnr, vbeln, lifnr, kunnr,
        ) = row

        # Cascading Quarantine Filter
        if (mblnr, mjahr, zeile) in dq_result.blocked_matdocs:
            continue
        if charg is None or (matnr, charg) in dq_result.blocked_batches:
            continue
        if aufnr is not None and aufnr in dq_result.blocked_orders:
            continue
        if (matnr, erfme) in dq_result.blocked_gtin_pairs:
            continue

        batch_uid = f"{matnr}#{charg}"
        if batch_uid not in batches:
            continue

        qty_entry = _to_decimal(erfmg)
        if qty_entry <= 0 or lgort is None:
            continue
        if (matnr, erfme) not in uom_factors:
            continue

        umrez, umren, ntgew = uom_factors[(matnr, erfme)]
        qty_kg = _q_kg(qty_entry * (umrez / umren) * ntgew)
        if qty_kg <= 0:
            continue

        clean_rows.append(
            _CleanMatdoc(
                mblnr=mblnr,
                mjahr=mjahr,
                zeile=zeile,
                budat=budat,
                bwart=bwart,
                matnr=matnr,
                werks=werks,
                lgort=lgort,
                umlgo=umlgo,
                charg=charg,
                batch_uid=batch_uid,
                erfmg=_q_kg(qty_entry),
                erfme=erfme,
                qty_kg=qty_kg,
                ebeln=ebeln,
                aufnr=aufnr,
                vbeln=vbeln,
                lifnr=lifnr,
                kunnr=kunnr,
            )
        )
    return clean_rows


def _load_clean_handling_units(
    cur,
    dq_result: DQResult,
    batches: dict[str, _BatchMeta],
    gtin_map: dict[tuple[str, str], str],
    partner_glns: dict[tuple[str, str], str],
) -> list[_CleanHU]:
    """Read staging.stg_handling_unit applying strict Cascading Quarantine Filtering."""
    cur.execute(
        """
        SELECT h.exidv_sscc, h.matnr, h.charg, h.vbeln,
               h.pack_uom, h.pack_qty, h.net_weight_kg, h.packing_ts,
               l.kunnr
        FROM staging.stg_handling_unit h
        JOIN staging.stg_likp l ON l.vbeln = h.vbeln
        ORDER BY h.exidv_sscc, h.matnr, h.charg
        """
    )
    clean_hus: list[_CleanHU] = []
    for sscc, matnr, charg, vbeln, pack_uom, pack_qty, net_weight_kg, packing_ts, kunnr in cur.fetchall():
        # Cascading Quarantine Filter
        if (sscc, matnr, charg) in dq_result.blocked_hus:
            continue
        if (matnr, charg) in dq_result.blocked_batches:
            continue
        if (matnr, "CS") in dq_result.blocked_gtin_pairs:
            continue

        batch_uid = f"{matnr}#{charg}"
        if batch_uid not in batches:
            continue
        if (matnr, "CS") not in gtin_map or ("CUSTOMER", kunnr) not in partner_glns:
            continue

        pq = _q_kg(_to_decimal(pack_qty))
        nw = _q_kg(_to_decimal(net_weight_kg))
        if pq <= 0 or nw <= 0:
            continue

        clean_hus.append(
            _CleanHU(
                sscc_18=sscc.strip(),
                matnr=matnr,
                charg=charg,
                batch_uid=batch_uid,
                vbeln=vbeln,
                pack_uom=pack_uom,
                pack_qty=pq,
                net_weight_kg=nw,
                packing_ts=packing_ts,
                kunnr=kunnr,
                carton_gtin_14=gtin_map[(matnr, "CS")],
            )
        )
    return clean_hus


def _insert_event_if_new(
    cur,
    *,
    event_id: str,
    idempotency_key: str,
    cte_type: str,
    event_ts: datetime,
    location_gln: str,
    partner_gln: str | None,
    sap_doc_type: str,
    sap_doc_ref: str,
    sap_bwart: str | None,
    retention_until_date: date,
) -> bool:
    """Insert event header idempotently; return True iff newly inserted."""
    cur.execute(
        """
        INSERT INTO canonical.can_cte_events (
            event_id, idempotency_key, cte_type, event_ts,
            location_gln, partner_gln, sap_doc_type, sap_doc_ref,
            sap_bwart, retention_until_date
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (idempotency_key) DO NOTHING
        RETURNING event_id
        """,
        (
            event_id,
            idempotency_key,
            cte_type,
            event_ts,
            location_gln,
            partner_gln,
            sap_doc_type,
            sap_doc_ref,
            sap_bwart,
            retention_until_date,
        ),
    )
    return cur.fetchone() is not None


def _insert_event_item(
    cur,
    *,
    event_id: str,
    item_role: str,
    batch_uid: str | None,
    gtin_14: str | None,
    sscc_18: str | None,
    qty_entry: Decimal,
    uom_entry: str,
    qty_kg: Decimal,
) -> None:
    cur.execute(
        """
        INSERT INTO canonical.can_cte_event_items (
            event_id, item_role, batch_uid, gtin_14, sscc_18,
            qty_entry, uom_entry, qty_kg
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (event_id, item_role, batch_uid, gtin_14, sscc_18, qty_entry, uom_entry, qty_kg),
    )


def _map_cte01_receiving(
    cur,
    clean_matdocs: list[_CleanMatdoc],
    loc_glns: dict[tuple[str, str], str],
    partner_glns: dict[tuple[str, str], str],
    batches: dict[str, _BatchMeta],
) -> int:
    """CTE-01: RECEIVING (PO Goods Receipt Mvt 101 at SL01)."""
    inserted = 0
    for md in clean_matdocs:
        if md.bwart != "101" or not md.ebeln:
            continue
        loc_gln = loc_glns.get((md.werks, md.lgort))
        partner_gln = partner_glns.get(("SUPPLIER", md.lifnr or ""))
        if not loc_gln or not partner_gln:
            continue

        batch = batches[md.batch_uid]
        eid = f"CTE-RECEIVING-{md.mblnr}-{md.mjahr}-{md.zeile}"
        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="RECEIVING",
            event_ts=_ts_vn(md.budat, 8, 0),
            location_gln=loc_gln,
            partner_gln=partner_gln,
            sap_doc_type="PO",
            sap_doc_ref=md.ebeln,
            sap_bwart="101",
            retention_until_date=batch.retention_until_date,
        ):
            _insert_event_item(
                cur,
                event_id=eid,
                item_role="INPUT",
                batch_uid=md.batch_uid,
                gtin_14=None,
                sscc_18=None,
                qty_entry=md.erfmg,
                uom_entry=md.erfme,
                qty_kg=md.qty_kg,
            )
            inserted += 1
    return inserted


def _map_cte02_qa_observation(
    cur,
    clean_matdocs: list[_CleanMatdoc],
    loc_glns: dict[tuple[str, str], str],
    batches: dict[str, _BatchMeta],
) -> int:
    """CTE-02: QA_OBSERVATION (11 clean batches: 5 ROH at SL01 + 6 FERT at SL02)."""
    # Compute inspected quantity strictly from post-quarantine GR 101 material documents
    gr101_totals: dict[str, tuple[Decimal, str, Decimal]] = {}
    for md in clean_matdocs:
        if md.bwart != "101":
            continue
        if md.batch_uid not in gr101_totals:
            gr101_totals[md.batch_uid] = (md.erfmg, md.erfme, md.qty_kg)
        else:
            prev_entry, uom, prev_kg = gr101_totals[md.batch_uid]
            gr101_totals[md.batch_uid] = (prev_entry + md.erfmg, uom, prev_kg + md.qty_kg)

    cur.execute(
        """
        SELECT matnr, charg, qa_date
        FROM staging.stg_batch_qa
        ORDER BY qa_date, matnr, charg
        """
    )
    inserted = 0
    for matnr, charg, qa_date in cur.fetchall():
        batch_uid = f"{matnr}#{charg}"
        if batch_uid not in batches or batch_uid not in gr101_totals:
            continue

        batch = batches[batch_uid]
        target_sloc = "SL01" if batch.mtart == "ROH" else "SL02"
        loc_gln = loc_glns[("VN01", target_sloc)]
        qty_entry, uom_entry, qty_kg = gr101_totals[batch_uid]

        eid = f"CTE-QA_OBSERVATION-{matnr}-{charg}"
        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="QA_OBSERVATION",
            event_ts=_ts_vn(qa_date, 9, 0),
            location_gln=loc_gln,
            partner_gln=None,
            sap_doc_type="QA",
            sap_doc_ref=batch_uid,
            sap_bwart=None,
            retention_until_date=batch.retention_until_date,
        ):
            _insert_event_item(
                cur,
                event_id=eid,
                item_role="MOVED",
                batch_uid=batch_uid,
                gtin_14=batch.gtin_14,
                sscc_18=None,
                qty_entry=qty_entry,
                uom_entry=uom_entry,
                qty_kg=qty_kg,
            )
            inserted += 1
    return inserted


def _insert_order_genealogy(
    cur,
    *,
    aufnr: str,
    event_id: str,
    input_by_batch: dict[str, Decimal],
    output_by_batch: dict[str, Decimal],
    total_scrap_kg: Decimal,
    total_process_loss_kg: Decimal,
) -> None:
    """Build N-N batch genealogy edges with residual adjustment (0.000 KG variance)."""
    input_items = sorted(input_by_batch.items())
    output_items = sorted(output_by_batch.items())
    total_input_kg = sum((kg for _, kg in input_items), Decimal("0.000"))
    total_output_kg = sum((kg for _, kg in output_items), Decimal("0.000"))

    pairs = [
        (in_uid, in_kg, out_uid, out_kg)
        for in_uid, in_kg in input_items
        for out_uid, out_kg in output_items
    ]
    edge_count = len(pairs)

    sum_ratios = Decimal("0.000000")
    sum_input = Decimal("0.000")
    sum_output = Decimal("0.000")
    sum_scrap = Decimal("0.000")

    for idx, (parent_uid, in_kg, child_uid, out_kg) in enumerate(pairs):
        is_last = idx == edge_count - 1
        if not is_last:
            exact_ratio = (in_kg / total_input_kg) * (out_kg / total_output_kg)
            ratio = _q_ratio(exact_ratio)
            alloc_input = _q_kg(total_input_kg * exact_ratio)
            alloc_output = _q_kg(total_output_kg * exact_ratio)
            alloc_scrap = _q_kg(total_scrap_kg * exact_ratio)
            sum_ratios += ratio
            sum_input += alloc_input
            sum_output += alloc_output
            sum_scrap += alloc_scrap
        else:
            ratio = Decimal("1.000000") - sum_ratios
            alloc_input = total_input_kg - sum_input
            alloc_output = total_output_kg - sum_output
            alloc_scrap = total_scrap_kg - sum_scrap

        # Guarantees exact horizontal balance on every edge AND exact vertical sum on every order
        alloc_process_loss = alloc_input - alloc_output - alloc_scrap

        cur.execute(
            """
            INSERT INTO canonical.can_batch_genealogy (
                parent_batch_uid, child_batch_uid, aufnr, event_id,
                allocation_ratio, allocated_input_kg, allocated_output_kg,
                allocated_scrap_kg, allocated_process_loss_kg
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (parent_batch_uid, child_batch_uid, aufnr) DO NOTHING
            """,
            (
                parent_uid,
                child_uid,
                aufnr,
                event_id,
                ratio,
                alloc_input,
                alloc_output,
                alloc_scrap,
                alloc_process_loss,
            ),
        )


def _map_cte03_transformation(
    cur,
    dq_result: DQResult,
    clean_matdocs: list[_CleanMatdoc],
    loc_glns: dict[tuple[str, str], str],
    gtin_map: dict[tuple[str, str], str],
    batches: dict[str, _BatchMeta],
) -> int:
    """CTE-03: TRANSFORMATION (4 clean production orders + 7 N-N genealogy edges)."""
    matdocs_by_order: dict[str, list[_CleanMatdoc]] = defaultdict(list)
    for md in clean_matdocs:
        if md.aufnr:
            matdocs_by_order[md.aufnr].append(md)

    cur.execute(
        """
        SELECT aufnr, werks, lgort, order_date, process_loss_kg
        FROM staging.stg_afko
        ORDER BY aufnr
        """
    )
    inserted = 0
    for aufnr, werks, lgort, order_date, process_loss_kg in cur.fetchall():
        if aufnr in dq_result.blocked_orders:
            continue
        docs = matdocs_by_order.get(aufnr, [])
        gi_261 = [d for d in docs if d.bwart == "261"]
        gr_101 = [d for d in docs if d.bwart == "101"]
        scrap_551 = [d for d in docs if d.bwart == "551"]
        if not gi_261 or not gr_101:
            continue

        loc_gln = loc_glns[(werks, lgort)]
        event_date = max(d.budat for d in gr_101)
        retention_date = max(batches[d.batch_uid].retention_until_date for d in gr_101)
        eid = f"CTE-TRANSFORMATION-{aufnr}"

        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="TRANSFORMATION",
            event_ts=_ts_vn(event_date, 14, 0),
            location_gln=loc_gln,
            partner_gln=None,
            sap_doc_type="PROD_ORDER",
            sap_doc_ref=aufnr,
            sap_bwart="261/551/101",
            retention_until_date=retention_date,
        ):
            input_by_batch: dict[str, Decimal] = defaultdict(lambda: Decimal("0.000"))
            output_by_batch: dict[str, Decimal] = defaultdict(lambda: Decimal("0.000"))
            total_scrap_kg = Decimal("0.000")

            for d in gi_261:
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="INPUT",
                    batch_uid=d.batch_uid,
                    gtin_14=None,
                    sscc_18=None,
                    qty_entry=d.erfmg,
                    uom_entry=d.erfme,
                    qty_kg=d.qty_kg,
                )
                input_by_batch[d.batch_uid] += d.qty_kg

            for d in gr_101:
                fg_gtin = gtin_map.get((d.matnr, d.erfme), batches[d.batch_uid].gtin_14)
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="OUTPUT",
                    batch_uid=d.batch_uid,
                    gtin_14=fg_gtin,
                    sscc_18=None,
                    qty_entry=d.erfmg,
                    uom_entry=d.erfme,
                    qty_kg=d.qty_kg,
                )
                output_by_batch[d.batch_uid] += d.qty_kg

            for d in scrap_551:
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="SCRAP",
                    batch_uid=d.batch_uid,
                    gtin_14=None,
                    sscc_18=None,
                    qty_entry=d.erfmg,
                    uom_entry=d.erfme,
                    qty_kg=d.qty_kg,
                )
                total_scrap_kg += d.qty_kg

            loss_kg = _q_kg(_to_decimal(process_loss_kg))
            if loss_kg > 0:
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="PROCESS_LOSS",
                    batch_uid=None,
                    gtin_14=None,
                    sscc_18=None,
                    qty_entry=loss_kg,
                    uom_entry="KG",
                    qty_kg=loss_kg,
                )

            _insert_order_genealogy(
                cur,
                aufnr=aufnr,
                event_id=eid,
                input_by_batch=dict(input_by_batch),
                output_by_batch=dict(output_by_batch),
                total_scrap_kg=total_scrap_kg,
                total_process_loss_kg=loss_kg,
            )
            inserted += 1
    return inserted


def _map_cte04_packing_transfer(
    cur,
    clean_matdocs: list[_CleanMatdoc],
    clean_hus: list[_CleanHU],
    loc_glns: dict[tuple[str, str], str],
    partner_glns: dict[tuple[str, str], str],
    batches: dict[str, _BatchMeta],
) -> int:
    """CTE-04: PACKING_TRANSFER (5 Internal Transfers 311 + 4 SSCC-18 Pallet HUs)."""
    inserted = 0

    # 4a. Internal SLoc Transfers (Mvt 311: SL01 -> SL02)
    for md in clean_matdocs:
        if md.bwart != "311" or not md.umlgo:
            continue
        dest_gln = loc_glns.get((md.werks, md.umlgo))
        if not dest_gln:
            continue

        batch = batches[md.batch_uid]
        eid = f"CTE-PACKING_TRANSFER-311-{md.mblnr}-{md.mjahr}-{md.zeile}"
        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="PACKING_TRANSFER",
            event_ts=_ts_vn(md.budat, 10, 0),
            location_gln=dest_gln,
            partner_gln=None,
            sap_doc_type="MATDOC_311",
            sap_doc_ref=f"{md.mblnr}-{md.mjahr}-{md.zeile}",
            sap_bwart="311",
            retention_until_date=batch.retention_until_date,
        ):
            _insert_event_item(
                cur,
                event_id=eid,
                item_role="MOVED",
                batch_uid=md.batch_uid,
                gtin_14=batch.gtin_14,
                sscc_18=None,
                qty_entry=md.erfmg,
                uom_entry=md.erfme,
                qty_kg=md.qty_kg,
            )
            inserted += 1

    # 4b. Pallet Packing (SSCC-18 Handling Units)
    hus_by_sscc: dict[str, list[_CleanHU]] = defaultdict(list)
    for hu in clean_hus:
        hus_by_sscc[hu.sscc_18].append(hu)

    sl02_gln = loc_glns[("VN01", "SL02")]
    for sscc, items in sorted(hus_by_sscc.items()):
        eid = f"CTE-PACKING_TRANSFER-HU-{sscc}"
        packing_ts = min(i.packing_ts for i in items)
        retention_date = max(batches[i.batch_uid].retention_until_date for i in items)

        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="PACKING_TRANSFER",
            event_ts=packing_ts,
            location_gln=sl02_gln,
            partner_gln=None,
            sap_doc_type="HU_PACK",
            sap_doc_ref=sscc,
            sap_bwart=None,
            retention_until_date=retention_date,
        ):
            for item in items:
                customer_gln = partner_glns[("CUSTOMER", item.kunnr)]
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="MOVED",
                    batch_uid=item.batch_uid,
                    gtin_14=item.carton_gtin_14,
                    sscc_18=sscc,
                    qty_entry=item.pack_qty,
                    uom_entry=item.pack_uom,
                    qty_kg=item.net_weight_kg,
                )
                cur.execute(
                    """
                    INSERT INTO canonical.can_handling_units (
                        sscc_18, carton_gtin_14, batch_uid, vbeln,
                        customer_gln, carton_qty, net_weight_kg
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        sscc,
                        item.carton_gtin_14,
                        item.batch_uid,
                        item.vbeln,
                        customer_gln,
                        item.pack_qty,
                        item.net_weight_kg,
                    ),
                )
            inserted += 1

    return inserted


def _map_cte05_shipping(
    cur,
    clean_matdocs: list[_CleanMatdoc],
    loc_glns: dict[tuple[str, str], str],
    partner_glns: dict[tuple[str, str], str],
    gtin_map: dict[tuple[str, str], str],
    batches: dict[str, _BatchMeta],
) -> int:
    """CTE-05: SHIPPING (Outbound Deliveries Mvt 601 grouped by VBELN)."""
    cur.execute("SELECT vbeln, batch_uid, sscc_18 FROM canonical.can_handling_units")
    hu_sscc_map = {(vbeln, uid): sscc for vbeln, uid, sscc in cur.fetchall()}

    ship_by_vbeln: dict[str, list[_CleanMatdoc]] = defaultdict(list)
    for md in clean_matdocs:
        if md.bwart == "601" and md.vbeln:
            ship_by_vbeln[md.vbeln].append(md)

    inserted = 0
    for vbeln, docs in sorted(ship_by_vbeln.items()):
        first = docs[0]
        loc_gln = loc_glns.get((first.werks, first.lgort))
        partner_gln = partner_glns.get(("CUSTOMER", first.kunnr or ""))
        if not loc_gln or not partner_gln:
            continue

        ship_date = max(d.budat for d in docs)
        retention_date = max(batches[d.batch_uid].retention_until_date for d in docs)
        eid = f"CTE-SHIPPING-{vbeln}"

        if _insert_event_if_new(
            cur,
            event_id=eid,
            idempotency_key=eid,
            cte_type="SHIPPING",
            event_ts=_ts_vn(ship_date, 17, 0),
            location_gln=loc_gln,
            partner_gln=partner_gln,
            sap_doc_type="DELIVERY",
            sap_doc_ref=vbeln,
            sap_bwart="601",
            retention_until_date=retention_date,
        ):
            for d in docs:
                item_gtin = gtin_map.get((d.matnr, d.erfme), batches[d.batch_uid].gtin_14)
                item_sscc = hu_sscc_map.get((vbeln, d.batch_uid))
                _insert_event_item(
                    cur,
                    event_id=eid,
                    item_role="SHIPPED",
                    batch_uid=d.batch_uid,
                    gtin_14=item_gtin,
                    sscc_18=item_sscc,
                    qty_entry=d.erfmg,
                    uom_entry=d.erfme,
                    qty_kg=d.qty_kg,
                )
            inserted += 1
    return inserted


def run_event_mapping(
    conn,
    dq_result: DQResult | None = None,
    gln_registry_path: Path = DEFAULT_GLN_REGISTRY,
) -> EventMappingSummary:
    """Execute idempotent CTE event, genealogy, and HU mapping into canonical.*."""
    if dq_result is None:
        dq_result = run_dq_validation(conn, gln_registry_path=gln_registry_path)
        run_master_mapping(conn, dq_result=dq_result, gln_registry_path=gln_registry_path)

    with conn:
        with conn.cursor() as cur:
            loc_glns, partner_glns, gtin_map, batches, uom_factors = _load_lookups(cur)
            clean_matdocs = _load_clean_matdocs(cur, dq_result, batches, uom_factors)
            clean_hus = _load_clean_handling_units(
                cur, dq_result, batches, gtin_map, partner_glns
            )

            ins_1 = _map_cte01_receiving(cur, clean_matdocs, loc_glns, partner_glns, batches)
            ins_2 = _map_cte02_qa_observation(cur, clean_matdocs, loc_glns, batches)
            ins_3 = _map_cte03_transformation(
                cur, dq_result, clean_matdocs, loc_glns, gtin_map, batches
            )
            ins_4 = _map_cte04_packing_transfer(
                cur, clean_matdocs, clean_hus, loc_glns, partner_glns, batches
            )
            ins_5 = _map_cte05_shipping(
                cur, clean_matdocs, loc_glns, partner_glns, gtin_map, batches
            )
            events_inserted = ins_1 + ins_2 + ins_3 + ins_4 + ins_5

            cur.execute(
                "SELECT cte_type, COUNT(*) FROM canonical.can_cte_events GROUP BY cte_type ORDER BY cte_type"
            )
            events_by_type = {cte: int(cnt) for cte, cnt in cur.fetchall()}
            events_total = sum(events_by_type.values())

            cur.execute("SELECT COUNT(*) FROM canonical.can_cte_event_items")
            items_total = int(cur.fetchone()[0])

            cur.execute("SELECT COUNT(*) FROM canonical.can_batch_genealogy")
            edges_total = int(cur.fetchone()[0])

            cur.execute("SELECT COUNT(*) FROM canonical.can_handling_units")
            hus_total = int(cur.fetchone()[0])

    return EventMappingSummary(
        dq_run_id=dq_result.run_id,
        dq_exceptions_count=dq_result.total_exceptions,
        events_inserted=events_inserted,
        events_total=events_total,
        events_by_type=events_by_type,
        event_items_total=items_total,
        genealogy_edges_total=edges_total,
        handling_units_total=hus_total,
    )


def _print_summary(summary: EventMappingSummary) -> None:
    print(f"=== EVENT MAPPING COMPLETED (dq_run_id={summary.dq_run_id}) ===")
    print(f"DQ Exceptions Logged             : {summary.dq_exceptions_count}")
    print(f"New CTE Events Inserted          : {summary.events_inserted}")
    print(f"canonical.can_cte_events         : {summary.events_total}")
    for cte_type in (
        "RECEIVING",
        "QA_OBSERVATION",
        "TRANSFORMATION",
        "PACKING_TRANSFER",
        "SHIPPING",
    ):
        print(f"  - {cte_type:<20}         : {summary.events_by_type.get(cte_type, 0)}")
    print(f"canonical.can_cte_event_items    : {summary.event_items_total}")
    print(f"canonical.can_batch_genealogy    : {summary.genealogy_edges_total}")
    print(f"canonical.can_handling_units     : {summary.handling_units_total}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run SAP-to-Vietnam CTE Event & Genealogy Mapper.")
    parser.add_argument(
        "--gln-registry",
        type=Path,
        default=DEFAULT_GLN_REGISTRY,
        help="Path to gln_registry.csv.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    conn = get_db_connection()
    try:
        summary = run_event_mapping(conn, gln_registry_path=args.gln_registry)
    finally:
        conn.close()
    _print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
