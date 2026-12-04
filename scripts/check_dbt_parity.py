"""Parity check: dbt semantic-layer metric values vs the runtime layer.

Reads the materialised `metrics` table from the dbt project's DuckDB
warehouse (run `dbt build` in integrations/dbt first) and compares every
(metric, key, value) row against `app.semantic.SemanticLayer`'s default
query for the same metric. Writes integrations/dbt/parity_results.json
and exits non-zero on any mismatch.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.data import OpsData  # noqa: E402
from app.semantic import SemanticLayer  # noqa: E402

DB_PATH = ROOT / "integrations" / "dbt" / "geothermal.duckdb"
OUT = ROOT / "integrations" / "dbt" / "parity_results.json"
METRICS = ("well_count", "active_well_count", "total_flow_rate",
           "mean_downhole_temp", "flow_decline_pct", "open_event_count",
           "equipment_issue_count")


def runtime_values():
    layer = SemanticLayer(OpsData())
    out = {}
    for name in METRICS:
        result = layer.query(name)
        for row in result["rows"]:
            out[(name, str(row["scope"]))] = float(row["value"])
    return out


def dbt_values():
    try:
        import duckdb
    except ImportError as exc:
        raise SystemExit(
            "the 'duckdb' python package is required (it ships with "
            "dbt-duckdb): pip install dbt-duckdb") from exc
    if not DB_PATH.exists():
        raise SystemExit(
            f"{DB_PATH} not found — run `dbt build --profiles-dir .` "
            "in integrations/dbt first")
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        rows = con.execute("select metric, key, value from metrics").fetchall()
    finally:
        con.close()
    return {(m, str(k)): float(v) for m, k, v in rows}


def main():
    runtime, dbt = runtime_values(), dbt_values()
    per_metric, mismatches = {}, []
    for name in METRICS:
        r = {k: v for (m, k), v in runtime.items() if m == name}
        d = {k: v for (m, k), v in dbt.items() if m == name}
        ok = set(r) == set(d) and all(abs(r[k] - d[k]) <= 0.011 for k in r)
        per_metric[name] = {
            "runtime_rows": len(r), "dbt_rows": len(d), "parity": ok}
        if not ok:
            mismatches.append({"metric": name, "runtime": r, "dbt": d})
    result = {
        "metrics_checked": len(METRICS),
        "metrics_at_parity": sum(1 for v in per_metric.values() if v["parity"]),
        "per_metric": per_metric,
        "mismatches": mismatches,
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
