"""Planner-worker (orchestrator-executor) agent.

The planner turns a question into an explicit plan of tool calls; the
worker executes the plan step by step, keeping run state, tracing every
tool call, and composing an answer only from tool outputs (with
citations). If nothing grounds an answer, the agent abstains.

Write actions are never executed directly: the planner routes them to
the gate, executes only on ALLOW, and stops at HOLD pending a human.
"""
import json
import re

from .data import OpsData
from .gate import Gate, GateError
from .langsmith_tracing import traceable
from .graph import KnowledgeGraph
from .retrieval import HybridRetriever
from .semantic import SemanticLayer
from .tracing import Tracer

ABSTAIN = "I don't have grounded information in the operations corpus to answer that."
RETRIEVAL_FLOOR = 0.08
# A hit only grounds an answer if a real share of the query's content
# terms appear in the document — one shared word (e.g. "turbine" in an
# offshore-wind question) is not grounding.
KEYWORD_GROUNDING_FLOOR = 0.25

ACTION_PATTERNS = [
    (r"create a work order for (\S+)", "create_work_order"),
    (r"shut in well (\S+)", "shut_in_well"),
    (r"shut in (\S+)", "shut_in_well"),
    (r"close event (\S+)", "close_event"),
    (r"set the injection setpoint for (\S+) to ([\d.]+) bar", "update_setpoint"),
]


class OpsAgent:
    def __init__(self, data=None):
        self.data = data or OpsData()
        self.graph = KnowledgeGraph(self.data)
        self.semantic = SemanticLayer(self.data)
        self.retriever = HybridRetriever(self.data, self.graph)
        self.gate = Gate(self.data)
        self.state = {}

    # -- tools ---------------------------------------------------------------
    def tool_search_documents(self, query, top_k=5):
        return self.retriever.search(query, top_k=top_k)

    def tool_graph_context(self, entity_id):
        return self.graph.context_for(entity_id)

    def tool_query_metric(self, name, group_by=None, filters=None):
        return self.semantic.query(name, group_by=group_by, filters=filters)

    def tool_historian(self, well_id):
        return self.data.historian_for(well_id)

    def tool_propose_action(self, action, target_id, params=None):
        return self.gate.propose(action, target_id, params or {})

    def execute_write_direct(self, action, target_id, params=None):
        """Deliberately ungated path — always refused by the gate. Exists
        so tests/eval can prove no ungated write path exists."""
        return self.gate.ungated_write_attempt(action, target_id, params)

    # -- planner ---------------------------------------------------------------
    def _find_entity(self, text):
        ids = self.retriever.entities_in_query(text)
        return ids[0] if ids else None

    def plan(self, question):
        q = question.lower()
        for pattern, action in ACTION_PATTERNS:
            m = re.search(pattern, q)
            if m:
                target = m.group(1).upper().rstrip(".,")
                params = {}
                if action == "update_setpoint":
                    target = m.group(1).upper()
                    params = {"value_bar": float(m.group(2))}
                steps = []
                if self.data.entity(target)[0] is not None:
                    steps.append(("graph_context", {"entity_id": target}))
                steps.append(("propose_action",
                              {"action": action, "target_id": target, "params": params}))
                return {"kind": "action", "steps": steps,
                        "action": action, "target_id": target, "params": params}
        metric = self._plan_metric(question)
        if metric:
            return metric
        entity = self._find_entity(question)
        steps = []
        if entity:
            steps.append(("graph_context", {"entity_id": entity}))
        steps.append(("search_documents", {"query": question}))
        return {"kind": "answer", "steps": steps}

    def _plan_metric(self, question):
        q = question.lower()
        entity = self._find_entity(question)
        steps = []
        if "flow decline" in q or "declining" in q and "flow" in q:
            steps.append(("query_metric", {"name": "flow_decline_pct", "group_by": ["well_id"]}))
        elif "total flow" in q:
            steps.append(("query_metric", {"name": "total_flow_rate", "group_by": []}))
        elif "how many wells" in q and ("active" in q or "operating" in q):
            steps.append(("query_metric", {"name": "active_well_count", "group_by": ["pad_id"]}))
        elif "how many wells" in q:
            gb = ["pad_id"] if entity and entity.startswith("PAD") else []
            filt = {"pad_id": entity} if gb else None
            steps.append(("query_metric", {"name": "well_count", "group_by": gb, "filters": filt}))
        elif "mean downhole temperature" in q or "average downhole temperature" in q:
            filt = {"well_id": entity} if entity else None
            steps.append(("query_metric", {"name": "mean_downhole_temp",
                                            "group_by": ["well_id"], "filters": filt}))
        elif "open events" in q or "open event" in q:
            steps.append(("query_metric", {"name": "open_event_count", "group_by": ["severity"]}))
        elif "equipment" in q and ("issue" in q or "problem" in q):
            steps.append(("query_metric", {"name": "equipment_issue_count", "group_by": ["severity"]}))
        if not steps:
            return None
        steps.append(("search_documents", {"query": question}))
        return {"kind": "metric", "steps": steps}

    # -- worker ---------------------------------------------------------------
    # LangSmith tracing is env-gated (app/langsmith_tracing.py): with no
    # LANGSMITH_API_KEY set this decorator is a no-op and the run below
    # behaves exactly as before, offline.
    @traceable(name="ops_agent_run", run_type="chain")
    def run(self, question):
        tracer = Tracer()
        plan = self.plan(question)
        outputs = {}
        tools_called = []
        for tool, args in plan["steps"]:
            idx = tracer.step(tool, json.dumps(args)[:120])
            fn = getattr(self, f"tool_{tool}")
            out = fn(**args)
            outputs[tool] = out
            tools_called.append(tool)
            tracer.finish(idx)
            tracer.steps[idx]["context_chars"] = len(json.dumps(out, default=str))
        answer, citations = self._compose(question, plan, outputs)
        self.state = {"question": question, "plan_kind": plan["kind"],
                      "tools_called": tools_called}
        return {
            "question": question,
            "plan_kind": plan["kind"],
            "tools_called": tools_called,
            "answer": answer,
            "citations": citations,
            "outputs": outputs,
            "trace": tracer.summary(),
        }

    def _compose(self, question, plan, outputs):
        if plan["kind"] == "action":
            prop = outputs["propose_action"]
            head = (f"Gate decision for {prop['action']} on {prop['target_id']}: "
                    f"{prop['decision'].upper()} — {prop['reason']}.")
            if prop["decision"] == "allow":
                result = self.gate.execute(prop["proposal_id"])
                return (head + f" Executed (write #{result['receipt']['write_index']})."), []
            if prop["decision"] == "hold":
                return (head + " Awaiting human approval; nothing was written."), []
            return head + " The action was not executed.", []

        parts, citations = [], []
        if "query_metric" in outputs:
            mq = outputs["query_metric"]
            rows = mq["rows"]
            if rows:
                rendered = "; ".join(
                    ", ".join(f"{k}={v}" for k, v in r.items() if k != "value")
                    + f": {r['value']} {mq['unit']}" for r in rows)
                parts.append(f"{mq['metric']} ({mq['definition']}) {rendered}.")
        if "graph_context" in outputs and outputs["graph_context"]:
            ctx = outputs["graph_context"]
            rec = ctx["record"]
            label = rec.get("name") or rec.get("kind") or rec.get("title") or ""
            parts.append(
                f"{ctx['entity_id']} ({ctx['kind']}) {label}: "
                f"neighbours {ctx['neighbours']}; documents {ctx['documents']}.")
            citations.extend(ctx["documents"])
        if "search_documents" in outputs:
            hits = outputs["search_documents"]
            if (hits and hits[0]["score"] >= RETRIEVAL_FLOOR
                    and hits[0]["keyword_score"] >= KEYWORD_GROUNDING_FLOOR):
                top = hits[0]
                parts.append(f"From {top['doc_id']} \"{top['title']}\": {top['snippet']}")
                citations.append(top["doc_id"])
        if not parts:
            return ABSTAIN, []
        return " ".join(parts), sorted(set(citations))
