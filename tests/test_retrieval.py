from app.data import OpsData
from app.graph import KnowledgeGraph
from app.retrieval import HybridRetriever


def make():
    data = OpsData()
    return HybridRetriever(data, KnowledgeGraph(data))


def test_topical_query_ranks_right_doc_first():
    r = make()
    hits = r.search("What is the procedure when annulus pressure rises during drilling?")
    assert hits[0]["doc_id"] == "DOC-DRL-02"


def test_scores_are_real_and_sorted():
    r = make()
    hits = r.search("calcite scale separator cleaning")
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] > 0


def test_graph_grounding_flag_for_entity_query():
    r = make()
    hits = r.search("Tell me about GEO-04")
    assert any(h["graph_grounded"] for h in hits)


def test_off_topic_query_scores_low_keyword_overlap():
    r = make()
    hits = r.search("What is the best way to lubricate an offshore wind turbine gearbox?")
    assert hits[0]["keyword_score"] < 0.25


def test_entities_in_query_detects_ids():
    r = make()
    assert r.entities_in_query("What happened to GEO-07 and EQ-ESP7?") == ["EQ-ESP7", "GEO-07"]
