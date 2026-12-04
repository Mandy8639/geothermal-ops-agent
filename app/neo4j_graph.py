"""Neo4j-backed knowledge graph (Tier A integration).

The same knowledge graph that `app.graph.KnowledgeGraph` builds in-process
(60 nodes / 98 edges over pads, wells, assets, equipment, events and
documents) can be loaded into a real Neo4j (Community) database:

- every entity becomes a node carrying the common label ``Entity`` plus a
  kind label (``Pad``, ``Well``, ``Asset``, ``Equipment``, ``Event``,
  ``Document``) and its scalar record fields as properties;
- every graph edge becomes a typed relationship (``ON_PAD``,
  ``ATTACHED_TO``, ``AFFECTS``, ``COVERS``, ``DOCUMENTS_EVENT``).

`Neo4jGraphStore` answers the same entity-context / neighbourhood queries
as the in-process graph, in Cypher. The in-process graph remains the
default runtime path (CI and the test suite run offline, with no server);
Neo4j is the integration path, exercised by `scripts/load_neo4j.py` and
parity-checked against the in-process graph by
`scripts/check_neo4j_parity.py`.

The load plan and every Cypher statement are built by pure functions in
this module so they are unit-testable without a server. The `neo4j`
driver is imported lazily — nothing in the default runtime needs it.
"""

LABELS = {
    "pad": "Pad",
    "well": "Well",
    "asset": "Asset",
    "equipment": "Equipment",
    "event": "Event",
    "document": "Document",
}

REL_TYPES = {
    "on_pad": "ON_PAD",
    "attached_to": "ATTACHED_TO",
    "affects": "AFFECTS",
    "covers": "COVERS",
    "documents_event": "DOCUMENTS_EVENT",
}
REL_FROM_TYPE = {v: k for k, v in REL_TYPES.items()}

# Properties copied onto nodes, per kind. Only scalars (and, for
# documents, the entity-id list) are stored — document bodies stay in
# the retrieval corpus, not the graph.
NODE_PROPS = {
    "pad": ("id", "name", "site", "phase"),
    "well": ("id", "pad_id", "type", "status", "depth_m", "spud_date"),
    "asset": ("id", "name", "kind", "site", "status", "rated_mw"),
    "equipment": ("id", "name", "kind", "attached_to"),
    "event": ("id", "kind", "severity", "status", "entity_id", "opened", "summary"),
    "document": ("id", "domain", "title", "entities"),
}


def build_load_plan(data):
    """Pure: OpsData -> {"nodes": [...], "relationships": [...]}.

    Node: {"label": <Neo4j label>, "props": {...}}.
    Relationship: {"from": id, "to": id, "type": <Neo4j rel type>} —
    directed exactly as the in-process graph constructs them.
    """
    nodes = []
    for kind in ("pad", "well", "asset", "equipment", "event", "document"):
        table = {
            "pad": data.pads, "well": data.wells, "asset": data.assets,
            "equipment": data.equipment, "event": data.events,
            "document": data.documents,
        }[kind]
        for rec in table.values():
            props = {k: rec[k] for k in NODE_PROPS[kind] if k in rec}
            nodes.append({"label": LABELS[kind], "kind": kind, "props": props})

    rels = []
    seen = set()

    def add(a, b, relation):
        key = (a, b, relation)
        if key in seen:
            return
        seen.add(key)
        rels.append({"from": a, "to": b, "type": REL_TYPES[relation]})

    for w in data.wells.values():
        add(w["id"], w["pad_id"], "on_pad")
    for eq in data.equipment.values():
        add(eq["id"], eq["attached_to"], "attached_to")
    for ev in data.events.values():
        add(ev["id"], ev["entity_id"], "affects")
    for doc in data.documents.values():
        for ent in doc["entities"]:
            if ent in data.entity_ids():
                add(doc["id"], ent, "covers")
            kind, _ = data.entity(ent)
            if kind == "event":
                add(doc["id"], ent, "documents_event")
    return {"nodes": nodes, "relationships": rels}


def node_cypher(label):
    """MERGE statement for one node of the given label."""
    return (
        f"MERGE (n:Entity:{label} {{id: $id}}) "
        "SET n += $props"
    )


def relationship_cypher(rel_type):
    return (
        "MATCH (a:Entity {id: $from_id}), (b:Entity {id: $to_id}) "
        f"MERGE (a)-[:{rel_type}]->(b)"
    )


CLEAR_CYPHER = "MATCH (n:Entity) DETACH DELETE n"

NEIGHBOURS_CYPHER = (
    "MATCH (n:Entity {id: $id})-[r]-(m:Entity) "
    "RETURN m.id AS id, type(r) AS relation "
    "ORDER BY m.id, relation"
)

SUBGRAPH_CYPHER = (
    "MATCH (n:Entity {{id: $id}})-[*0..{depth}]-(m:Entity) "
    "RETURN DISTINCT m.id AS id ORDER BY id"
)

STATS_CYPHER_NODES = "MATCH (n:Entity) RETURN count(n) AS nodes"
STATS_CYPHER_EDGES = "MATCH (:Entity)-[r]->(:Entity) RETURN count(r) AS edges"


class Neo4jGraphStore:
    """Graph store backed by a running Neo4j server (Bolt).

    Mirrors the query surface of `KnowledgeGraph` that the agent uses:
    `neighbors`, `subgraph` (node set) and `stats`.
    """

    def __init__(self, uri="bolt://localhost:7687", user="neo4j",
                 password="geothermal-dev"):
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:  # pragma: no cover - env dependent
            raise RuntimeError(
                "the 'neo4j' python driver is not installed; "
                "pip install neo4j to use the Neo4j graph store") from exc
        self._driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self._driver.close()

    def load(self, data):
        """Replace the Entity graph in Neo4j with the plan for `data`."""
        plan = build_load_plan(data)
        with self._driver.session() as session:
            session.run(CLEAR_CYPHER)
            for node in plan["nodes"]:
                props = dict(node["props"])
                node_id = props.pop("id")
                session.run(node_cypher(node["label"]),
                            id=node_id, props={"id": node_id, **props})
            for rel in plan["relationships"]:
                session.run(relationship_cypher(rel["type"]),
                            from_id=rel["from"], to_id=rel["to"])
        return {"nodes": len(plan["nodes"]),
                "relationships": len(plan["relationships"])}

    def neighbors(self, node, relations=None):
        with self._driver.session() as session:
            rows = session.run(NEIGHBOURS_CYPHER, id=node).data()
        out = []
        for row in rows:
            rel = REL_FROM_TYPE.get(row["relation"], row["relation"])
            if relations is None or rel in relations:
                out.append({"id": row["id"], "relation": rel})
        return out

    def subgraph_nodes(self, start, depth=2):
        cypher = SUBGRAPH_CYPHER.format(depth=int(depth))
        with self._driver.session() as session:
            rows = session.run(cypher, id=start).data()
        return sorted(r["id"] for r in rows)

    def stats(self):
        with self._driver.session() as session:
            nodes = session.run(STATS_CYPHER_NODES).single()["nodes"]
            edges = session.run(STATS_CYPHER_EDGES).single()["edges"]
        return {"nodes": nodes, "edges": edges}
