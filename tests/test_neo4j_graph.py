"""Offline tests for the Neo4j integration: the load plan and Cypher
construction are pure functions and must be testable with no server.
The live-server path is exercised by scripts/check_neo4j_parity.py."""
from app.data import OpsData
from app.graph import KnowledgeGraph
from app.neo4j_graph import (
    LABELS, REL_TYPES, build_load_plan, node_cypher, relationship_cypher,
    NEIGHBOURS_CYPHER, SUBGRAPH_CYPHER,
)


def _plan():
    return build_load_plan(OpsData())


def test_load_plan_counts_match_in_process_graph():
    plan = _plan()
    stats = KnowledgeGraph(OpsData()).stats()
    assert len(plan["nodes"]) == stats["nodes"] == 60
    assert len(plan["relationships"]) == stats["edges"] == 98


def test_load_plan_labels_and_props():
    plan = _plan()
    by_kind = {}
    for node in plan["nodes"]:
        by_kind.setdefault(node["kind"], []).append(node)
        assert node["label"] == LABELS[node["kind"]]
        assert "id" in node["props"]
    assert {k: len(v) for k, v in by_kind.items()} == {
        "pad": 3, "well": 12, "asset": 5, "equipment": 12,
        "event": 12, "document": 16,
    }
    well = next(n for n in plan["nodes"] if n["props"]["id"] == "GEO-01")
    assert well["props"]["pad_id"] == "PAD-N1"
    doc = next(n for n in plan["nodes"] if n["kind"] == "document")
    assert "body" not in doc["props"]  # bodies stay in the corpus
    assert isinstance(doc["props"]["entities"], list)


def test_load_plan_relationship_types():
    plan = _plan()
    types = {r["type"] for r in plan["relationships"]}
    assert types == set(REL_TYPES.values())
    # a document covering an event carries both relations
    doc_event = [r for r in plan["relationships"]
                 if r["type"] in ("COVERS", "DOCUMENTS_EVENT")]
    assert doc_event


def test_cypher_construction():
    assert node_cypher("Well").startswith("MERGE (n:Entity:Well {id: $id})")
    rel = relationship_cypher("ON_PAD")
    assert "MERGE (a)-[:ON_PAD]->(b)" in rel
    assert "$id" in NEIGHBOURS_CYPHER and "type(r)" in NEIGHBOURS_CYPHER
    assert "*0..2" in SUBGRAPH_CYPHER.format(depth=2)
