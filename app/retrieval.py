"""Hybrid retrieval over the document corpus (azure-energy-assistant
pattern, re-implemented): TF-IDF cosine (vector) blended with keyword
overlap, plus graph-aware expansion — documents linked in the knowledge
graph to entities named in the query, or to those entities' neighbours,
get a bounded boost. All scoring is real code over the corpus; nothing
is hard-coded per question.
"""
import math
import re
from collections import Counter

from .data import OpsData
from .graph import KnowledgeGraph

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is",
    "are", "what", "which", "how", "does", "do", "with", "at", "by",
    "from", "that", "this", "it", "as", "be", "per", "about", "say",
    "says", "should", "we", "our", "their", "its", "into", "than",
}


def tokens(text):
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOP and len(t) > 2]


class HybridRetriever:
    def __init__(self, data: OpsData, graph: KnowledgeGraph):
        self.data = data
        self.graph = graph
        self.docs = data.documents
        self.doc_tokens = {}
        df = Counter()
        for did, doc in self.docs.items():
            toks = tokens(doc["title"] + " " + doc["body"])
            self.doc_tokens[did] = Counter(toks)
            for t in set(toks):
                df[t] += 1
        n = len(self.docs)
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}

    def _tfidf(self, counts):
        return {t: c * self.idf.get(t, 1.0) for t, c in counts.items()}

    @staticmethod
    def _cosine(a, b):
        common = set(a) & set(b)
        if not common:
            return 0.0
        dot = sum(a[t] * b[t] for t in common)
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        return dot / (na * nb) if na and nb else 0.0

    def entities_in_query(self, query):
        found = []
        for eid in self.data.entity_ids():
            if eid.lower() in query.lower():
                found.append(eid)
        return sorted(found)

    def search(self, query, top_k=5):
        q_counts = Counter(tokens(query))
        q_vec = self._tfidf(q_counts)
        q_terms = set(q_counts)
        entities = self.entities_in_query(query)
        # graph expansion: entities one hop from any named entity
        expanded = set(entities)
        for eid in entities:
            for nb in self.graph.neighbors(eid):
                expanded.add(nb["id"])
        results = []
        for did, doc in self.docs.items():
            d_vec = self._tfidf(self.doc_tokens[did])
            vector = self._cosine(q_vec, d_vec)
            d_terms = set(self.doc_tokens[did])
            keyword = len(q_terms & d_terms) / len(q_terms) if q_terms else 0.0
            score = 0.7 * vector + 0.3 * keyword
            graph_hit = bool(set(doc["entities"]) & expanded)
            if graph_hit and entities:
                score += 0.05
            results.append({
                "doc_id": did,
                "title": doc["title"],
                "domain": doc["domain"],
                "score": round(score, 4),
                "vector_score": round(vector, 4),
                "keyword_score": round(keyword, 4),
                "graph_grounded": graph_hit,
                "entities": doc["entities"],
                "snippet": doc["body"][:280],
            })
        results.sort(key=lambda r: (-r["score"], r["doc_id"]))
        return results[:top_k]
