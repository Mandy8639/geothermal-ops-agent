"""Load the synthetic ops tables and document corpus."""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class OpsData:
    def __init__(self, data_dir: Path = DATA_DIR):
        tables = json.loads((data_dir / "ops_tables.json").read_text())
        self.pads = {r["id"]: r for r in tables["pads"]}
        self.wells = {r["id"]: r for r in tables["wells"]}
        self.assets = {r["id"]: r for r in tables["assets"]}
        self.equipment = {r["id"]: r for r in tables["equipment"]}
        self.events = {r["id"]: r for r in tables["events"]}
        self.historian = tables["historian"]
        self.documents = {
            d["id"]: d for d in json.loads((data_dir / "documents.json").read_text())
        }

    def entity(self, entity_id: str):
        """Return (kind, record) for any entity id, or (None, None)."""
        for kind, table in (
            ("pad", self.pads), ("well", self.wells), ("asset", self.assets),
            ("equipment", self.equipment), ("event", self.events),
            ("document", self.documents),
        ):
            if entity_id in table:
                return kind, table[entity_id]
        return None, None

    def entity_ids(self):
        ids = set()
        for table in (self.pads, self.wells, self.assets, self.equipment,
                      self.events, self.documents):
            ids.update(table)
        return ids

    def historian_for(self, well_id: str):
        return [r for r in self.historian if r["well_id"] == well_id]
