"""Generate the dbt seed CSVs from data/ops_tables.json.

The dbt project in integrations/dbt models the same structured ops
tables the runtime semantic layer reads. Seeds are checked in so
`dbt build` works standalone; regenerate with this script if the
synthetic corpus is ever regenerated.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ROOT / "integrations" / "dbt" / "seeds"
TABLES = ("pads", "wells", "assets", "equipment", "events", "historian")


def main():
    tables = json.loads((ROOT / "data" / "ops_tables.json").read_text())
    SEEDS.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        rows = tables[name]
        path = SEEDS / f"{name}.csv"
        with path.open("w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"{path.relative_to(ROOT)}: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
