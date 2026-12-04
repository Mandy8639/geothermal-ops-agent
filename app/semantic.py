"""Semantic layer over the ops tables.

Metric-view style definitions: every metric is a named, governed business
concept with a definition, unit, source tables and allowed dimensions.
Callers (the agent, the MCP server, humans via the CLI) query metrics by
name through this layer only — nobody writes ad-hoc queries against the
raw tables. Unknown metrics, dimensions or filter values are rejected.
"""
from statistics import mean

from .data import OpsData

# metric name -> definition metadata. `dimensions` are the group-by keys
# the metric supports; filters may use the same keys.
METRICS = {
    "well_count": {
        "definition": "Count of wells, groupable by pad, type or status.",
        "unit": "wells",
        "sources": ["wells"],
        "dimensions": ["pad_id", "type", "status"],
    },
    "active_well_count": {
        "definition": "Wells currently producing, injecting or monitoring.",
        "unit": "wells",
        "sources": ["wells"],
        "dimensions": ["pad_id", "type"],
    },
    "total_flow_rate": {
        "definition": "Sum of the latest historian flow rate per well.",
        "unit": "kg/s",
        "sources": ["historian", "wells"],
        "dimensions": ["pad_id", "type"],
    },
    "mean_downhole_temp": {
        "definition": "Mean downhole temperature over the historian window.",
        "unit": "degC",
        "sources": ["historian", "wells"],
        "dimensions": ["well_id", "pad_id"],
    },
    "flow_decline_pct": {
        "definition": "Percent change in flow: mean of first 3 historian days vs last 3 days, per well.",
        "unit": "percent",
        "sources": ["historian"],
        "dimensions": ["well_id"],
    },
    "open_event_count": {
        "definition": "Events with status open or acknowledged, groupable by severity or the pad of the affected well.",
        "unit": "events",
        "sources": ["events", "wells"],
        "dimensions": ["severity", "pad_id"],
    },
    "equipment_issue_count": {
        "definition": "Open or acknowledged events whose primary entity is a piece of equipment.",
        "unit": "events",
        "sources": ["events", "equipment"],
        "dimensions": ["severity"],
    },
}

ACTIVE_STATUSES = {"producing", "injecting", "monitoring"}


class SemanticError(ValueError):
    pass


class SemanticLayer:
    def __init__(self, data: OpsData):
        self.data = data

    def list_metrics(self):
        return [
            {"name": name, **meta} for name, meta in sorted(METRICS.items())
        ]

    def describe(self, name):
        if name not in METRICS:
            raise SemanticError(f"unknown metric: {name}")
        return {"name": name, **METRICS[name]}

    def _latest_flow(self):
        latest = {}
        for row in self.data.historian:
            cur = latest.get(row["well_id"])
            if cur is None or row["date"] > cur["date"]:
                latest[row["well_id"]] = row
        return latest

    def _pad_of_event(self, ev):
        kind, _ = self.data.entity(ev["entity_id"])
        if kind == "well":
            return self.data.wells[ev["entity_id"]]["pad_id"]
        if kind == "equipment":
            host = self.data.equipment[ev["entity_id"]]["attached_to"]
            hkind, _ = self.data.entity(host)
            if hkind == "well":
                return self.data.wells[host]["pad_id"]
            if hkind == "pad":
                return host
        return None

    def query(self, name, group_by=None, filters=None):
        """Governed metric query. Returns rows of {key..., value} plus the
        metric definition so every answer carries its own provenance."""
        meta = self.describe(name)  # raises on unknown metric
        group_by = group_by or []
        filters = filters or {}
        for dim in group_by:
            if dim not in meta["dimensions"]:
                raise SemanticError(
                    f"dimension {dim} not allowed for metric {name}; allowed: {meta['dimensions']}")
        for key in filters:
            if key not in meta["dimensions"] and key not in ("well_id",):
                raise SemanticError(f"filter {key} not allowed for metric {name}")

        groups = {}

        def emit(key, value):
            groups.setdefault(key, []).append(value)

        d = self.data
        if name == "well_count":
            for w in d.wells.values():
                emit(tuple(w[g] for g in group_by) or ("all",), 1)
            rows = [(k, sum(v)) for k, v in groups.items()]
        elif name == "active_well_count":
            for w in d.wells.values():
                if w["status"] in ACTIVE_STATUSES:
                    emit(tuple(w[g] for g in group_by) or ("all",), 1)
            rows = [(k, sum(v)) for k, v in groups.items()]
        elif name == "total_flow_rate":
            latest = self._latest_flow()
            for wid, row in latest.items():
                w = d.wells[wid]
                key = tuple(w[g] for g in group_by) or ("all",)
                emit(key, row["flow_rate_kg_s"])
            rows = [(k, round(sum(v), 2)) for k, v in groups.items()]
        elif name == "mean_downhole_temp":
            temps = {}
            for row in d.historian:
                if group_by == ["well_id"]:
                    key = (row["well_id"],)
                elif group_by == ["pad_id"]:
                    key = (d.wells[row["well_id"]]["pad_id"],)
                else:
                    key = ("all",)
                temps.setdefault(key, []).append(row["downhole_temp_c"])
            rows = [(k, round(mean(v), 2)) for k, v in temps.items()]
        elif name == "flow_decline_pct":
            by_well = {}
            for row in d.historian:
                by_well.setdefault(row["well_id"], []).append(row)
            rows = []
            for wid, series in sorted(by_well.items()):
                series.sort(key=lambda r: r["date"])
                flows = [r["flow_rate_kg_s"] for r in series]
                if len(flows) < 6 or mean(flows[:3]) == 0:
                    continue
                pct = (mean(flows[-3:]) - mean(flows[:3])) / mean(flows[:3]) * 100.0
                rows.append(((wid,), round(pct, 2)))
        elif name == "open_event_count":
            for ev in d.events.values():
                if ev["status"] not in ("open", "acknowledged"):
                    continue
                vals = {}
                for g in group_by:
                    vals[g] = ev["severity"] if g == "severity" else self._pad_of_event(ev)
                emit(tuple(vals[g] for g in group_by) or ("all",), 1)
            rows = [(k, sum(v)) for k, v in groups.items()]
        elif name == "equipment_issue_count":
            for ev in d.events.values():
                if ev["status"] not in ("open", "acknowledged"):
                    continue
                kind, _ = d.entity(ev["entity_id"])
                if kind != "equipment":
                    continue
                key = tuple(ev[g] for g in group_by) or ("all",)
                emit(key, 1)
            rows = [(k, sum(v)) for k, v in groups.items()]
        else:  # pragma: no cover - describe() guards this
            raise SemanticError(f"metric not implemented: {name}")

        # apply filters on grouped keys
        if filters:
            kept = []
            for key, value in rows:
                keymap = dict(zip(group_by or ["all"], key))
                if all(str(keymap.get(fk)) == str(fv) for fk, fv in filters.items()):
                    kept.append((key, value))
            rows = kept

        out_rows = []
        for key, value in sorted(rows, key=lambda kv: str(kv[0])):
            row = {g: k for g, k in zip(group_by or ["scope"], key)}
            row["value"] = value
            out_rows.append(row)
        return {
            "metric": name,
            "definition": meta["definition"],
            "unit": meta["unit"],
            "group_by": group_by,
            "filters": filters,
            "rows": out_rows,
        }
