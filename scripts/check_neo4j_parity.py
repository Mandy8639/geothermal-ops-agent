"""Parity check: Neo4j graph store vs the in-process knowledge graph.

For every entity, compares (a) the 1-hop neighbourhood as a set of
(id, relation) pairs and (b) the depth-2 subgraph node set, between
Neo4j (Cypher) and `app.graph.KnowledgeGraph`. Writes the result to
integrations/neo4j/parity_results.json and exits non-zero on any
mismatch.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.data import OpsData  # noqa: E402
from app.graph import KnowledgeGraph  # noqa: E402
from app.neo4j_graph import Neo4jGraphStore  # noqa: E402

OUT = ROOT / "integrations" / "neo4j" / "parity_results.json"


def neighbour_set(rows):
    return {(r["id"], r["relation"]) for r in rows}


def main():
    data = OpsData()
    local = KnowledgeGraph(data)
    store = Neo4jGraphStore(
        uri=os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        user=os.environ.get("NEO4J_USER", "neo4j"),
        password=os.environ.get("NEO4J_PASSWORD", "geothermal-dev"),
    )
    entities = sorted(data.entity_ids())
    neighbour_ok, subgraph_ok, mismatches = 0, 0, []
    try:
        for eid in entities:
            if neighbour_set(store.neighbors(eid)) == neighbour_set(local.neighbors(eid)):
                neighbour_ok += 1
            else:
                mismatches.append({"entity": eid, "check": "neighbours"})
            if store.subgraph_nodes(eid, depth=2) == local.subgraph(eid, depth=2)["nodes"]:
                subgraph_ok += 1
            else:
                mismatches.append({"entity": eid, "check": "subgraph_depth2"})
        stats = store.stats()
    finally:
        store.close()
    result = {
        "entities_checked": len(entities),
        "neighbourhood_parity": f"{neighbour_ok}/{len(entities)}",
        "subgraph_depth2_parity": f"{subgraph_ok}/{len(entities)}",
        "neo4j_stats": stats,
        "in_process_stats": local.stats(),
        "mismatches": mismatches,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
