"""Knowledge graph over the ops tables and documents.

Nodes: pads, wells, assets, equipment, events, documents.
Edges (undirected for traversal, labelled):
  well --on_pad--> pad
  equipment --attached_to--> well|asset|pad
  event --affects--> entity
  document --covers--> entity
  event --documented_by--> document   (when a document covers the event id)
Graph context is used to ground retrieval and agent answers in the
entities actually connected to a question.
"""
from collections import deque

from .data import OpsData


class KnowledgeGraph:
    def __init__(self, data: OpsData):
        self.data = data
        self.adj = {}  # node -> list of (neighbour, relation)
        for eid in data.entity_ids():
            self.adj[eid] = []
        for w in data.wells.values():
            self._add(w["id"], w["pad_id"], "on_pad")
        for eq in data.equipment.values():
            self._add(eq["id"], eq["attached_to"], "attached_to")
        for ev in data.events.values():
            self._add(ev["id"], ev["entity_id"], "affects")
        for doc in data.documents.values():
            for ent in doc["entities"]:
                if ent in self.adj:
                    self._add(doc["id"], ent, "covers")
            for ent in doc["entities"]:
                kind, _ = data.entity(ent)
                if kind == "event":
                    self._add(doc["id"], ent, "documents_event")

    def _add(self, a, b, relation):
        self.adj[a].append((b, relation))
        self.adj[b].append((a, relation))

    def neighbors(self, node, relations=None):
        if node not in self.adj:
            return []
        out = []
        for nb, rel in self.adj[node]:
            if relations is None or rel in relations:
                out.append({"id": nb, "relation": rel})
        return out

    def subgraph(self, start, depth=2):
        """BFS neighbourhood up to `depth` hops. Returns sorted node ids
        and the traversed edges."""
        if start not in self.adj:
            return {"nodes": [], "edges": []}
        seen = {start}
        edges = []
        frontier = deque([(start, 0)])
        while frontier:
            node, d = frontier.popleft()
            if d >= depth:
                continue
            for nb, rel in self.adj[node]:
                edges.append({"from": node, "to": nb, "relation": rel})
                if nb not in seen:
                    seen.add(nb)
                    frontier.append((nb, d + 1))
        return {"nodes": sorted(seen), "edges": edges}

    def documents_for(self, entity_id):
        return sorted(
            nb for nb, rel in self.adj.get(entity_id, []) if rel in ("covers", "documents_event")
            and self.data.entity(nb)[0] == "document"
        )

    def entities_for_document(self, doc_id):
        kind, doc = self.data.entity(doc_id)
        if kind != "document":
            return []
        return list(doc["entities"])

    def context_for(self, entity_id, depth=2):
        """Grounding context for one entity: its record plus its graph
        neighbourhood grouped by kind."""
        kind, record = self.data.entity(entity_id)
        if kind is None:
            return None
        sub = self.subgraph(entity_id, depth=depth)
        grouped = {}
        for nid in sub["nodes"]:
            if nid == entity_id:
                continue
            nkind, _ = self.data.entity(nid)
            grouped.setdefault(nkind, []).append(nid)
        return {
            "entity_id": entity_id,
            "kind": kind,
            "record": record,
            "neighbours": {k: sorted(v) for k, v in sorted(grouped.items())},
            "documents": self.documents_for(entity_id),
        }

    def stats(self):
        edges = sum(len(v) for v in self.adj.values()) // 2
        return {"nodes": len(self.adj), "edges": edges}
