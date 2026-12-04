"""Build docs/snapshot.json for the static GitHub Pages dashboard.

Everything in the snapshot comes from real runs of the agent, the
semantic layer, the graph and the frozen eval — the dashboard is a
static rendering of this file and needs no server.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import OpsAgent  # noqa: E402

DEMO_QUESTIONS = [
    "Tell me about GEO-04",
    "How many open events are there?",
    "Which well has the largest flow decline?",
    "What is the procedure when annulus pressure rises during drilling?",
    "Create a work order for EQ-VLV3 to repair the injection valve",
    "Set the injection setpoint for GEO-03 to 120 bar",
    "How do nuclear fusion reactors cool their plasma?",
]


def main():
    agent = OpsAgent()
    runs = []
    for q in DEMO_QUESTIONS:
        run = agent.run(q)
        prop = run["outputs"].get("propose_action")
        runs.append({
            "question": q,
            "plan_kind": run["plan_kind"],
            "tools_called": run["tools_called"],
            "answer": run["answer"],
            "citations": run["citations"],
            "gate_decision": prop["decision"] if prop else None,
            "latency_ms": run["trace"]["total_latency_ms"],
        })
    snapshot = {
        "graph": agent.graph.stats(),
        "counts": {
            "wells": len(agent.data.wells),
            "pads": len(agent.data.pads),
            "assets": len(agent.data.assets),
            "equipment": len(agent.data.equipment),
            "events": len(agent.data.events),
            "documents": len(agent.data.documents),
            "historian_rows": len(agent.data.historian),
        },
        "metrics": agent.semantic.list_metrics(),
        "sample_metrics": {
            "well_count_by_pad": agent.tool_query_metric("well_count", ["pad_id"]),
            "open_events_by_severity": agent.tool_query_metric("open_event_count", ["severity"]),
            "total_flow_rate": agent.tool_query_metric("total_flow_rate", []),
            "flow_decline_pct": agent.tool_query_metric("flow_decline_pct", ["well_id"]),
        },
        "eval": json.loads((ROOT / "eval" / "results.json").read_text()),
        "demo_runs": runs,
        "events": sorted(agent.data.events.values(), key=lambda e: e["opened"], reverse=True),
    }
    (ROOT / "docs" / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    print("snapshot written:", len(runs), "demo runs")


if __name__ == "__main__":
    main()
