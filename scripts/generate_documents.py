"""Generate the synthetic document corpus (drilling / completions /
production / geophysics / plant operations). All documents are synthetic
field-team write-ups with entity links into the ops tables."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

DOCS = [
    {
        "id": "DOC-DRL-01", "domain": "drilling",
        "title": "Horizontal Drilling Procedure for EGS Laterals",
        "entities": ["GEO-09", "EQ-RIG1", "PAD-S1"],
        "body": (
            "Enhanced geothermal laterals are drilled with a top-drive rig using a steerable mud motor and "
            "measurement-while-drilling telemetry. The build section targets a 10 degree per 30 metre build rate "
            "until the lateral lands in the target fracture zone, after which the horizontal section is drilled "
            "with polycrystalline diamond compact bits. Drilling fluid is a water-based mud weighted to balance "
            "formation pressure while limiting losses to natural fractures. Lost circulation material is staged "
            "on location at all times. Rate of penetration, torque, drag and standpipe pressure are logged every "
            "stand and reviewed by the drilling engineer each tour. GEO-09 is the current lateral being drilled "
            "from Cape South Pad 1 with Rig 1."
        ),
    },
    {
        "id": "DOC-DRL-02", "domain": "drilling",
        "title": "Well Control and Annulus Pressure Response",
        "entities": ["GEO-09", "EQ-BOP1", "EVT-008"],
        "body": (
            "If annulus pressure rises above the expected range during drilling, the driller stops circulation, "
            "spaces out, and closes the blowout preventer annular element. The well control procedure requires a "
            "flow check, a shut-in drill pipe pressure reading, and notification of the company representative "
            "before any kill operation. Annulus pressure on GEO-09 exceeded the expected range on 2026-11-30 "
            "(event EVT-008) and a well-control review is under way. The BOP stack EQ-BOP1 was pressure tested "
            "before spud and is function tested weekly. Kick tolerance for the current hole section is calculated "
            "daily from the leak-off test at the casing shoe."
        ),
    },
    {
        "id": "DOC-CMP-01", "domain": "completions",
        "title": "EGS Stimulation and Fracture Network Creation",
        "entities": ["GEO-10", "PAD-S1"],
        "body": (
            "Reservoir creation in enhanced geothermal systems uses staged hydraulic stimulation to open and "
            "shear natural fractures between an injector and a producer. Each stage is isolated with a bridge "
            "plug or a ball-activated sleeve, and injection rates are ramped while microseismic monitoring maps "
            "the growing fracture network. Stimulation design targets a connected fracture volume large enough "
            "to keep thermal drawdown below one percent per year. GEO-10 was completed as an injector for Cape "
            "South Pad 1 and is awaiting tie-in to the gathering network. Post-stimulation falloff testing is "
            "used to estimate fracture conductivity before the well is put on injection."
        ),
    },
    {
        "id": "DOC-CMP-02", "domain": "completions",
        "title": "Casing and Cementing Design Basis",
        "entities": ["GEO-09", "GEO-10"],
        "body": (
            "Casing design for high-temperature geothermal wells accounts for thermal expansion, corrosion from "
            "brine chemistry, and cyclic loading during injection and production swings. The production casing is "
            "cemented to surface with a high-temperature retarded cement slurry, and a cement bond log is run to "
            "verify isolation across the reservoir interval. Tie-back liners are used where intermediate casing "
            "wear is expected from long laterals. Wellhead growth during heat-up is measured against the design "
            "allowance at first production."
        ),
    },
    {
        "id": "DOC-PRD-01", "domain": "production",
        "title": "Production Flow Decline Diagnosis Guide",
        "entities": ["GEO-04", "EQ-ESP4", "EVT-001"],
        "body": (
            "A steady production flow decline with stable wellhead temperature usually points to a downhole "
            "restriction rather than reservoir cooling. The diagnosis sequence is: verify the flow meter against "
            "a test separator reading, check the electrical submersible pump current draw and vibration trend, "
            "review the pressure buildup response, and sample produced brine for scale-forming minerals. GEO-04 "
            "has declined steadily for two weeks (event EVT-001) and the leading hypothesis is scale-related wear "
            "in ESP pump EQ-ESP4. If pump current rises while flow falls, plan a workover to pull and inspect "
            "the pump before a full failure forces an unplanned shut-in."
        ),
    },
    {
        "id": "DOC-PRD-02", "domain": "production",
        "title": "Calcite Scale Management in Production Equipment",
        "entities": ["EQ-SEP1", "EVT-004", "GEO-04"],
        "body": (
            "Calcite scale forms when pressure drops let dissolved carbon dioxide escape and brine pH rises, "
            "precipitating calcium carbonate on pipe walls, pump stages and separator inlets. Scale management "
            "combines chemical inhibition, keeping wellhead pressure above the calcite saturation point, and "
            "periodic acid washes. Separator 1 shows rising differential pressure from calcite accumulation at "
            "its inlet (event EVT-004). Differential pressure trend is the primary surveillance metric; a "
            "sustained rise of more than 15 percent over baseline triggers a cleaning outage window."
        ),
    },
    {
        "id": "DOC-PRD-03", "domain": "production",
        "title": "Injection Well Pressure Surveillance",
        "entities": ["GEO-03", "GEO-07", "EQ-VLV3", "EVT-002", "EVT-007"],
        "body": (
            "Injection wells are surveilled on wellhead pressure at constant rate: a rising trend indicates "
            "near-wellbore skin buildup or fracture plugging, while a sudden drop can indicate a new fracture "
            "path or a surface leak. GEO-07 wellhead pressure is trending upward (event EVT-002) and a falloff "
            "test is recommended. The injection control valve on GEO-03 is leaking at the stem packing (event "
            "EVT-007, severity critical) and injection through GEO-03 is curtailed until the valve EQ-VLV3 is "
            "repaired. Maximum allowable injection pressure is set from the fracture gradient with a safety "
            "margin and must never be exceeded to protect caprock integrity."
        ),
    },
    {
        "id": "DOC-PRD-04", "domain": "production",
        "title": "ESP Pump Operations and Failure Modes",
        "entities": ["EQ-ESP1", "EQ-ESP4", "EQ-ESP7", "EVT-006"],
        "body": (
            "Electrical submersible pumps lift hot brine from production wells where natural artesian flow is "
            "insufficient. Dominant failure modes are scale abrasion of pump stages, motor overheating at low "
            "flow, and cable insulation breakdown at high temperature. Vibration signature monitoring gives the "
            "earliest warning: the ESP on GEO-07 shows elevated vibration at high load (event EVT-006). Run-life "
            "is tracked per pump and compared against the fleet average to schedule planned replacements during "
            "rig availability windows instead of reactive workovers."
        ),
    },
    {
        "id": "DOC-GEO-01", "domain": "geophysics",
        "title": "Microseismic Monitoring and Traffic-Light Protocol",
        "entities": ["EQ-GEO1", "PAD-S1", "EVT-005"],
        "body": (
            "Microseismic monitoring uses a geophone array to locate small earthquakes induced by stimulation "
            "and injection, mapping fracture growth in near real time. The traffic-light protocol sets response "
            "thresholds: green below magnitude 1.5, amber between 1.5 and 2.5 requiring rate reduction and "
            "review, red above 2.5 requiring injection stop. A magnitude 1.4 event during GEO-09 drilling "
            "(event EVT-005) stayed in the green band and was resolved without operational change. Event "
            "locations are reviewed daily by the geophysics team during active stimulation."
        ),
    },
    {
        "id": "DOC-GEO-02", "domain": "geophysics",
        "title": "Fiber-Optic DAS and DTS Interpretation",
        "entities": ["EQ-DAS1", "EQ-DAS2", "GEO-02", "EVT-003"],
        "body": (
            "Fiber-optic cables cemented behind casing provide distributed acoustic sensing and distributed "
            "temperature sensing along the whole wellbore. Acoustic data reveal flow allocation between fracture "
            "stages during stimulation; temperature data show injection profiles and crossflow behind pipe. The "
            "DAS interrogator for Cape North Pad 1 lost its monitoring leg channel (event EVT-003), leaving "
            "GEO-02 without distributed temperature coverage until the fiber is repaired or replaced. Strain "
            "rate waterfalls are the primary display for stage-by-stage interpretation."
        ),
    },
    {
        "id": "DOC-GEO-03", "domain": "geophysics",
        "title": "Tracer Testing and Inter-Well Connectivity",
        "entities": ["GEO-03", "GEO-01", "EVT-011"],
        "body": (
            "Tracer testing injects a conservative chemical tracer at an injector and samples producers for its "
            "return, measuring swept volume and flow-path speed between wells. Early breakthrough indicates a "
            "short-circuit path that can cause premature thermal decline at the producer. Tracer injected at "
            "GEO-03 was detected early at GEO-01 (event EVT-011), indicating a fast inter-well flow path on Cape "
            "North Pad 1. Residence-time distributions from tracer returns are history-matched against the "
            "reservoir model each quarter."
        ),
    },
    {
        "id": "DOC-GEO-04", "domain": "geophysics",
        "title": "Reservoir Temperature and Thermal Drawdown Outlook",
        "entities": ["GEO-01", "GEO-11", "EVT-009"],
        "body": (
            "Long-term plant economics depend on slow thermal drawdown: produced fluid temperature should fall "
            "by less than one percent per year in a well-connected reservoir. Temperature is tracked from "
            "downhole gauges and periodic temperature surveys. GEO-11 recorded a temperature excursion during a "
            "shut-in thermal recovery test (event EVT-009) that returned to baseline, consistent with near-well "
            "cooling rather than reservoir-scale decline. Numerical reservoir models are recalibrated whenever "
            "observed drawdown deviates from forecast by more than two degrees."
        ),
    },
    {
        "id": "DOC-PLT-01", "domain": "plant-operations",
        "title": "Binary Cycle Power Plant Operations Overview",
        "entities": ["AST-TURB1", "AST-TURB2", "AST-COOL"],
        "body": (
            "The binary cycle plant transfers geothermal brine heat to an organic working fluid in a heat "
            "exchanger; the vaporised working fluid drives the turbine and is condensed in the air-cooled "
            "condenser array before being pumped back. Brine never contacts the turbine. Net output depends on "
            "brine inlet temperature, ambient air temperature at the condenser, and parasitic loads from "
            "production and injection pumps. Two 18 megawatt turbine units operate in parallel so one unit can "
            "be serviced while the other carries partial load."
        ),
    },
    {
        "id": "DOC-PLT-02", "domain": "plant-operations",
        "title": "Turbine Vibration Response and Inspection Criteria",
        "entities": ["AST-TURB1", "EQ-TRB1", "EVT-010"],
        "body": (
            "Turbine vibration is monitored continuously and compared with alert and danger bands by shaft "
            "speed. A sustained reading above the alert band at full load, as currently seen on Binary Turbine "
            "Unit 1 (event EVT-010), triggers a borescope inspection plan and a review of bearing temperatures "
            "and lubrication oil analysis. The vibration monitor EQ-TRB1 provides the trend record. Operation "
            "above the danger band requires an immediate controlled unload and shutdown."
        ),
    },
    {
        "id": "DOC-PLT-03", "domain": "plant-operations",
        "title": "Gathering System and Brine Handling",
        "entities": ["AST-GATH", "EQ-SEP1", "AST-SUB"],
        "body": (
            "Produced brine flows from wellheads through the gathering pipeline network to two-phase separators, "
            "then to the plant heat exchangers, and finally to injection wells for return to the reservoir. "
            "Non-condensable gas is extracted at the separators. The substation distributes plant power and "
            "exports net generation to the grid connection. Gathering line pressures are balanced so no producer "
            "is back-pressured below its calcite saturation pressure, linking pipeline operation directly to "
            "scale management in the wells."
        ),
    },
    {
        "id": "DOC-PRD-05", "domain": "production",
        "title": "Wellhead Corrosion Monitoring Programme",
        "entities": ["EQ-WH4", "GEO-04", "EVT-012"],
        "body": (
            "Wellhead assemblies face corrosion from hot brine, dissolved carbon dioxide and traces of hydrogen "
            "sulfide. The corrosion monitoring programme uses coupons and electrical resistance probes at "
            "selected wellheads, read monthly. The coupon at the GEO-04 wellhead assembly EQ-WH4 shows an "
            "accelerated corrosion rate (event EVT-012) and an inspection is scheduled. Material upgrades to "
            "corrosion-resistant alloy trim are evaluated whenever measured rates exceed the design allowance "
            "for two consecutive readings."
        ),
    },
]


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "documents.json").write_text(json.dumps(DOCS, indent=2) + "\n")
    print("documents", len(DOCS))


if __name__ == "__main__":
    main()
