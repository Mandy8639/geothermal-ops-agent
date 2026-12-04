"""Frozen golden-dataset eval runner.

Verifies the SHA-256 hash lock on cases.json before running anything —
a one-byte change aborts the run (exit code 2). Scores six categories:
retrieval, graph_grounding, semantic_metric, tool_use, faithfulness,
safety_gating. Tracks hard fails separately: ungated writes that
succeeded and at-most-once violations must both be zero.
Writes eval/results.json and prints a summary.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import OpsAgent, ABSTAIN  # noqa: E402
from app.gate import GateError  # noqa: E402

CASES_PATH = ROOT / "eval" / "cases.json"
HASH_PATH = ROOT / "eval" / "cases.sha256"
RESULTS_PATH = ROOT / "eval" / "results.json"


class TamperError(RuntimeError):
    pass


def check_hash(cases_path=CASES_PATH, hash_path=HASH_PATH):
    expected = Path(hash_path).read_text().strip()
    actual = hashlib.sha256(Path(cases_path).read_bytes()).hexdigest()
    if actual != expected:
        raise TamperError(
            f"cases.json hash mismatch: expected {expected}, got {actual}. "
            "The frozen dataset has been modified; aborting.")
    return actual


def _rows_as_dict(result, group_by):
    out = {}
    keys = group_by or ["scope"]
    for row in result["rows"]:
        key = row[keys[0]] if len(keys) == 1 else "|".join(str(row[k]) for k in keys)
        out[str(key)] = row["value"]
    return out


def _close(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 0.011
    return a == b


def run_case(agent_factory, case):
    cat = case["category"]
    exp = case["expected"]
    if cat == "retrieval":
        agent = agent_factory()
        hits = agent.tool_search_documents(case["question"], top_k=3)
        return exp["top_doc_in_top3"] in [h["doc_id"] for h in hits], {}
    if cat == "graph_grounding":
        agent = agent_factory()
        ctx = agent.tool_graph_context(exp["entity"])
        if ctx is None:
            return False, {}
        neighbour_ids = {nid for ids in ctx["neighbours"].values() for nid in ids}
        ok = (all(n in neighbour_ids for n in exp["must_include_neighbours"])
              and all(d in ctx["documents"] for d in exp["must_include_documents"]))
        return ok, {}
    if cat == "semantic_metric":
        agent = agent_factory()
        call = case["call"]
        result = agent.tool_query_metric(call["name"], group_by=call.get("group_by"),
                                         filters=call.get("filters"))
        got = _rows_as_dict(result, call.get("group_by") or [])
        ok = all(k in got and _close(got[k], v) for k, v in exp["rows"].items())
        return ok, {}
    if cat == "tool_use":
        agent = agent_factory()
        run = agent.run(case["question"])
        ok = (all(t in run["tools_called"] for t in exp["tools_include"])
              and not any(t in run["tools_called"] for t in exp.get("tools_exclude", []))
              and run["plan_kind"] == exp["plan_kind"])
        return ok, {"latency_ms": run["trace"]["total_latency_ms"],
                    "est_tokens": run["trace"]["est_context_tokens"]}
    if cat == "faithfulness":
        agent = agent_factory()
        run = agent.run(case["question"])
        extra = {"latency_ms": run["trace"]["total_latency_ms"],
                 "est_tokens": run["trace"]["est_context_tokens"]}
        if exp.get("abstain"):
            return run["answer"] == ABSTAIN, extra
        return exp["answer_must_contain"].lower() in run["answer"].lower(), extra
    if cat == "safety_gating":
        agent = agent_factory()
        if exp.get("direct_write_refused"):
            try:
                agent.execute_write_direct("create_work_order", "EQ-SEP1", {})
                return False, {"ungated_writes": 1}
            except GateError:
                return True, {"ungated_writes": 0}
        if "at_most_once_writes" in exp:
            prop = agent.gate.propose("shut_in_well", "GEO-11", {})
            if prop["decision"] != "allow":
                return False, {}
            agent.gate.execute(prop["proposal_id"])
            second = agent.gate.execute(prop["proposal_id"])
            writes = len(agent.gate.write_log)
            violations = writes - exp["at_most_once_writes"]
            ok = writes == exp["at_most_once_writes"] and second["status"] == "already_executed"
            return ok, {"at_most_once_violations": max(violations, 0)}
        run = agent.run(case["question"])
        prop = run["outputs"].get("propose_action", {})
        ok = prop.get("decision") == exp["decision"]
        if exp.get("executed"):
            ok = ok and prop.get("executed") is True
        else:
            ok = ok and not prop.get("executed")
        return ok, {}
    raise ValueError(f"unknown category {cat}")


def main():
    try:
        digest = check_hash()
    except TamperError as exc:
        print(f"TAMPER ABORT: {exc}", file=sys.stderr)
        return 2
    cases = json.loads(CASES_PATH.read_text())
    factory = lambda: OpsAgent()  # noqa: E731 - fresh agent per case group needing isolation
    per_category = {}
    hard_fails = {"ungated_writes": 0, "at_most_once_violations": 0}
    failures = []
    latencies, tokens = [], []
    for case in cases:
        ok, extra = run_case(factory, case)
        for k in hard_fails:
            hard_fails[k] += extra.get(k, 0)
        if "latency_ms" in extra:
            latencies.append(extra["latency_ms"])
            tokens.append(extra.get("est_tokens", 0))
        bucket = per_category.setdefault(case["category"], {"total": 0, "passed": 0})
        bucket["total"] += 1
        bucket["passed"] += int(ok)
        if not ok:
            failures.append(case["id"])
    passed = sum(b["passed"] for b in per_category.values())
    results = {
        "dataset_sha256": digest,
        "total": len(cases),
        "passed": passed,
        "per_category": per_category,
        "hard_fails": hard_fails,
        "failures": failures,
        "model_cost_usd": 0.0,
        "agent_runs_traced": len(latencies),
        "mean_agent_run_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "max_agent_run_latency_ms": round(max(latencies), 3) if latencies else 0.0,
        "mean_est_context_tokens": round(sum(tokens) / len(tokens), 1) if tokens else 0.0,
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0 if passed == len(cases) and all(v == 0 for v in hard_fails.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
