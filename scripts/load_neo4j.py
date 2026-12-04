"""Load the knowledge graph into a running Neo4j server.

Requires: a Neo4j server (see docker-compose.yml) and the `neo4j`
python driver (`pip install neo4j`). Connection settings come from
NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD, defaulting to the
docker-compose dev service.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.data import OpsData  # noqa: E402
from app.neo4j_graph import Neo4jGraphStore  # noqa: E402


def main():
    store = Neo4jGraphStore(
        uri=os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        user=os.environ.get("NEO4J_USER", "neo4j"),
        password=os.environ.get("NEO4J_PASSWORD", "geothermal-dev"),
    )
    try:
        loaded = store.load(OpsData())
        stats = store.stats()
    finally:
        store.close()
    print(f"loaded: {loaded['nodes']} nodes, {loaded['relationships']} relationships")
    print(f"server stats: {stats['nodes']} nodes, {stats['edges']} relationships")
    return 0


if __name__ == "__main__":
    sys.exit(main())
