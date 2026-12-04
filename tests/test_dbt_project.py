"""Offline tests for the dbt integration: the checked-in project must
stay in sync with the runtime semantic layer it mirrors. These tests
read files only — `dbt build` and the value parity check run locally
(scripts/check_dbt_parity.py), not in CI."""
import csv
import json
import re
from pathlib import Path

from app.semantic import METRICS

ROOT = Path(__file__).resolve().parent.parent
DBT = ROOT / "integrations" / "dbt"


def test_seeds_match_ops_tables():
    tables = json.loads((ROOT / "data" / "ops_tables.json").read_text())
    for name, rows in tables.items():
        with (DBT / "seeds" / f"{name}.csv").open() as fh:
            seed_rows = list(csv.DictReader(fh))
        assert len(seed_rows) == len(rows), name
        assert [r["id"] if "id" in r else r["well_id"] for r in seed_rows] == \
               [r["id"] if "id" in r else r["well_id"] for r in rows], name


def test_dbt_metrics_cover_runtime_metrics():
    metrics_yml = (DBT / "models" / "semantic" / "metrics.yml").read_text()
    names = re.findall(r"^  - name: (\w+)$", metrics_yml, flags=re.M)
    assert set(names) == set(METRICS), names
    metrics_sql = (DBT / "models" / "marts" / "metrics.sql").read_text()
    for name in METRICS:
        assert f"'{name}'" in metrics_sql


def test_dbt_project_files_present():
    for rel in ("dbt_project.yml", "profiles.yml",
                "models/semantic/semantic_models.yml",
                "models/marts/events_enriched.sql",
                "models/marts/historian_latest.sql",
                "models/marts/flow_decline.sql"):
        assert (DBT / rel).exists(), rel
    semantic = (DBT / "models" / "semantic" / "semantic_models.yml").read_text()
    for model in ("wells", "historian", "historian_latest", "events", "flow_decline"):
        assert f"name: {model}" in semantic
