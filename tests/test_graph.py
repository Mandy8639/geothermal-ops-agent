from app.data import OpsData
from app.graph import KnowledgeGraph


def test_graph_builds_all_nodes():
    g = KnowledgeGraph(OpsData())
    stats = g.stats()
    # 3 pads + 12 wells + 5 assets + 12 equipment + 12 events + 16 documents
    assert stats["nodes"] == 60
    assert stats["edges"] > 60


def test_well_neighbours_include_pad_equipment_event():
    g = KnowledgeGraph(OpsData())
    ctx = g.context_for("GEO-04")
    assert ctx["kind"] == "well"
    assert "PAD-N1" in ctx["neighbours"]["pad"]
    assert "EQ-ESP4" in ctx["neighbours"]["equipment"]
    assert "EVT-001" in ctx["neighbours"]["event"]
    assert "DOC-PRD-01" in ctx["documents"]


def test_event_links_to_document():
    g = KnowledgeGraph(OpsData())
    ctx = g.context_for("EVT-007")
    assert "EQ-VLV3" in ctx["neighbours"]["equipment"]
    assert "DOC-PRD-03" in ctx["documents"]


def test_unknown_entity_context_is_none():
    g = KnowledgeGraph(OpsData())
    assert g.context_for("NOPE-99") is None


def test_subgraph_depth_limit():
    g = KnowledgeGraph(OpsData())
    one = g.subgraph("GEO-04", depth=1)
    two = g.subgraph("GEO-04", depth=2)
    assert set(one["nodes"]) < set(two["nodes"])
