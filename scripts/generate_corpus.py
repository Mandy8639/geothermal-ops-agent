"""Generate the synthetic geothermal operations corpus.

Deterministic: historian values come from closed-form formulas per well
(no RNG), so every aggregate in the eval golden set is reproducible.
All data is synthetic. No real Fervo Energy data is used anywhere.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

PADS = [
    {"id": "PAD-N1", "name": "Cape North Pad 1", "site": "Cape Station", "phase": "Phase I"},
    {"id": "PAD-N2", "name": "Cape North Pad 2", "site": "Cape Station", "phase": "Phase I"},
    {"id": "PAD-S1", "name": "Cape South Pad 1", "site": "Cape Station", "phase": "Phase II"},
]

# id, pad, type, status, depth_m, spud_date
WELLS = [
    ("GEO-01", "PAD-N1", "producer", "producing", 2610, "2025-03-14"),
    ("GEO-02", "PAD-N1", "producer", "producing", 2745, "2025-04-02"),
    ("GEO-03", "PAD-N1", "injector", "injecting", 2490, "2025-04-20"),
    ("GEO-04", "PAD-N1", "producer", "producing", 2830, "2025-05-09"),
    ("GEO-05", "PAD-N2", "producer", "producing", 2680, "2025-06-11"),
    ("GEO-06", "PAD-N2", "injector", "injecting", 2555, "2025-06-30"),
    ("GEO-07", "PAD-N2", "producer", "producing", 2905, "2025-07-18"),
    ("GEO-08", "PAD-N2", "monitoring", "monitoring", 2310, "2025-08-05"),
    ("GEO-09", "PAD-S1", "producer", "drilling", 1420, "2026-10-27"),
    ("GEO-10", "PAD-S1", "injector", "completed", 2475, "2026-08-19"),
    ("GEO-11", "PAD-S1", "producer", "shut-in", 2715, "2026-05-22"),
    ("GEO-12", "PAD-S1", "monitoring", "monitoring", 2280, "2026-09-14"),
]

ASSETS = [
    {"id": "AST-TURB1", "name": "Binary Turbine Unit 1", "kind": "power-unit", "site": "Cape Station", "status": "online", "rated_mw": 18.0},
    {"id": "AST-TURB2", "name": "Binary Turbine Unit 2", "kind": "power-unit", "site": "Cape Station", "status": "online", "rated_mw": 18.0},
    {"id": "AST-GATH", "name": "Gathering Pipeline Network", "kind": "gathering", "site": "Cape Station", "status": "online", "rated_mw": None},
    {"id": "AST-COOL", "name": "Air-Cooled Condenser Array", "kind": "cooling", "site": "Cape Station", "status": "online", "rated_mw": None},
    {"id": "AST-SUB", "name": "Cape Station Substation", "kind": "electrical", "site": "Cape Station", "status": "online", "rated_mw": None},
]

# id, name, kind, attached_to (well or asset id)
EQUIPMENT = [
    ("EQ-RIG1", "Top-Drive Drilling Rig 1", "drilling-rig", "GEO-09"),
    ("EQ-BOP1", "Blowout Preventer Stack 1", "well-control", "GEO-09"),
    ("EQ-ESP1", "Downhole ESP Pump GEO-01", "pump", "GEO-01"),
    ("EQ-ESP4", "Downhole ESP Pump GEO-04", "pump", "GEO-04"),
    ("EQ-ESP7", "Downhole ESP Pump GEO-07", "pump", "GEO-07"),
    ("EQ-DAS1", "Fiber-Optic DAS Interrogator 1", "sensing", "PAD-N1"),
    ("EQ-DAS2", "Fiber-Optic DAS Interrogator 2", "sensing", "PAD-N2"),
    ("EQ-SEP1", "Two-Phase Separator 1", "separator", "AST-GATH"),
    ("EQ-VLV3", "Injection Control Valve GEO-03", "valve", "GEO-03"),
    ("EQ-GEO1", "Microseismic Geophone Array", "sensing", "PAD-S1"),
    ("EQ-WH4", "Wellhead Assembly GEO-04", "wellhead", "GEO-04"),
    ("EQ-TRB1", "Turbine Vibration Monitor", "sensing", "AST-TURB1"),
]

# id, kind, severity, status, primary entity, opened, summary
EVENTS = [
    ("EVT-001", "flow_decline", "high", "open", "GEO-04", "2026-11-19",
     "GEO-04 production flow has declined steadily over two weeks; ESP pump EQ-ESP4 suspected of scale-related wear."),
    ("EVT-002", "pressure_rise", "medium", "open", "GEO-07", "2026-11-24",
     "GEO-07 wellhead pressure trending upward; possible near-wellbore skin buildup."),
    ("EVT-003", "fiber_break", "high", "acknowledged", "EQ-DAS1", "2026-11-12",
     "Fiber-optic DAS channel lost on PAD-N1 monitoring leg; distributed temperature data unavailable for GEO-02."),
    ("EVT-004", "scale_buildup", "medium", "open", "EQ-SEP1", "2026-11-26",
     "Calcite scale accumulation detected in Separator 1 inlet; differential pressure rising."),
    ("EVT-005", "microseismic", "low", "resolved", "PAD-S1", "2026-10-29",
     "M1.4 microseismic event recorded during GEO-09 drilling; within traffic-light protocol green threshold."),
    ("EVT-006", "pump_vibration", "medium", "acknowledged", "EQ-ESP7", "2026-11-21",
     "ESP pump on GEO-07 showing elevated vibration signature at high load."),
    ("EVT-007", "valve_leak", "critical", "open", "EQ-VLV3", "2026-11-28",
     "Injection control valve on GEO-03 leaking at the stem packing; injection rate curtailed pending repair."),
    ("EVT-008", "casing_pressure", "high", "open", "GEO-09", "2026-11-30",
     "Annulus pressure above expected range during GEO-09 drilling; well-control review under way with BOP stack EQ-BOP1."),
    ("EVT-009", "temp_excursion", "low", "resolved", "GEO-11", "2026-09-16",
     "GEO-11 downhole temperature excursion during shut-in thermal recovery test; returned to baseline."),
    ("EVT-010", "turbine_vibration", "medium", "open", "AST-TURB1", "2026-11-25",
     "Binary Turbine Unit 1 vibration above alert band at full load; monitor EQ-TRB1 tracking."),
    ("EVT-011", "tracer_breakthrough", "low", "acknowledged", "GEO-03", "2026-11-08",
     "Tracer injected at GEO-03 detected early at GEO-01, indicating a fast inter-well flow path."),
    ("EVT-012", "wellhead_corrosion", "medium", "open", "EQ-WH4", "2026-11-27",
     "Corrosion coupon at GEO-04 wellhead assembly shows accelerated rate; inspection scheduled."),
]

# Historian: wells with sensors, 14 daily points (2026-11-18 .. 2026-12-01)
# well -> (base_temp_c, base_pressure_bar, base_flow_kg_s, flow_trend_per_day, pressure_trend_per_day)
HISTORIAN_SPEC = {
    "GEO-01": (238.0, 41.0, 38.0, 0.00, 0.00),
    "GEO-02": (241.0, 42.5, 35.0, 0.05, 0.00),
    "GEO-03": (205.0, 68.0, 44.0, 0.00, 0.10),   # injector
    "GEO-04": (244.0, 43.0, 40.0, -0.55, 0.05),  # declining flow (EVT-001)
    "GEO-05": (236.0, 40.0, 33.0, 0.00, 0.00),
    "GEO-06": (198.0, 66.0, 41.0, 0.00, 0.00),   # injector
    "GEO-07": (247.0, 44.0, 42.0, 0.00, 0.28),   # rising pressure (EVT-002)
    "GEO-11": (229.0, 38.0, 0.0, 0.00, 0.00),    # shut-in: temp/pressure only
}
DAYS = 14
START = "2026-11-18"


def historian():
    rows = []
    import datetime as _dt
    start = _dt.date.fromisoformat(START)
    for well, (bt, bp, bf, ft, pt) in HISTORIAN_SPEC.items():
        for d in range(DAYS):
            day = start + _dt.timedelta(days=d)
            wave = math.sin(d * 0.9 + len(well)) * 0.4
            rows.append({
                "well_id": well,
                "date": day.isoformat(),
                "downhole_temp_c": round(bt + wave * 2.0 + d * 0.05, 2),
                "wellhead_pressure_bar": round(bp + pt * d + wave * 0.3, 2),
                "flow_rate_kg_s": round(max(bf + ft * d + (wave if bf else 0.0), 0.0), 2),
            })
    return rows


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    tables = {
        "pads": PADS,
        "wells": [
            {"id": w, "pad_id": p, "type": t, "status": s, "depth_m": d, "spud_date": sd}
            for (w, p, t, s, d, sd) in WELLS
        ],
        "assets": ASSETS,
        "equipment": [
            {"id": e, "name": n, "kind": k, "attached_to": a}
            for (e, n, k, a) in EQUIPMENT
        ],
        "events": [
            {"id": e, "kind": k, "severity": sev, "status": st, "entity_id": ent,
             "opened": op, "summary": sm}
            for (e, k, sev, st, ent, op, sm) in EVENTS
        ],
        "historian": historian(),
    }
    (DATA / "ops_tables.json").write_text(json.dumps(tables, indent=2) + "\n")
    print("wells", len(tables["wells"]), "equipment", len(tables["equipment"]),
          "events", len(tables["events"]), "historian rows", len(tables["historian"]))


if __name__ == "__main__":
    main()
