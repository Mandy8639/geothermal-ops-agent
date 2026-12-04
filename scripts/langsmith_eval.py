"""LangSmith dataset export + (gated) LangSmith evaluation.

Usage:
  python scripts/langsmith_eval.py export [--out PATH]
      Convert the frozen golden dataset (eval/cases.json, hash-locked)
      into LangSmith dataset format and write it as JSON. Works fully
      offline; no LangSmith account or key involved.

  python scripts/langsmith_eval.py run
      Upload the dataset to LangSmith and run an evaluation of the
      agent against it. REQUIRES LANGSMITH_API_KEY (or
      LANGCHAIN_API_KEY) and the langsmith SDK. Without a key this
      prints the execution-pending notice and exits 3 — no LangSmith
      run is claimed anywhere until this has actually run with a key
      from Mani's own LangSmith workspace.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval.run_eval import check_hash, CASES_PATH  # noqa: E402
from app.langsmith_tracing import api_key_present  # noqa: E402

DATASET_NAME = "geothermal-ops-golden"
DEFAULT_OUT = ROOT / "eval" / "langsmith_dataset.json"


def build_dataset():
    """Frozen cases -> LangSmith dataset payload (pure, offline)."""
    check_hash()  # never export from a tampered dataset
    cases = json.loads(Path(CASES_PATH).read_text())
    examples = [
        {
            "inputs": {"question": c["question"]},
            "outputs": {"expected": c["expected"]},
            "metadata": {"case_id": c["id"], "category": c["category"]},
        }
        for c in cases
    ]
    return {
        "name": DATASET_NAME,
        "description": ("Frozen golden dataset for geothermal-ops-agent "
                        "(48 cases, SHA-256 hash-locked in eval/cases.json)."),
        "examples": examples,
    }


def cmd_export(args):
    payload = build_dataset()
    out = Path(args.out)
    out.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"exported {len(payload['examples'])} examples to {out}")
    return 0


def cmd_run(args):  # pragma: no cover - requires a real LangSmith key
    if not api_key_present():
        print("EXECUTION PENDING: no LANGSMITH_API_KEY / LANGCHAIN_API_KEY "
              "is set. Set one from your own LangSmith workspace and "
              "re-run to upload the dataset and execute the evaluation. "
              "No LangSmith run has happened yet.")
        return 3
    try:
        from langsmith import Client, evaluate
    except ImportError:
        print("the 'langsmith' SDK is not installed: pip install langsmith")
        return 3

    from app.agent import OpsAgent

    client = Client()
    payload = build_dataset()
    if client.has_dataset(dataset_name=DATASET_NAME):
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    else:
        dataset = client.create_dataset(
            DATASET_NAME, description=payload["description"])
        client.create_examples(
            dataset_id=dataset.id,
            examples=[{"inputs": e["inputs"], "outputs": e["outputs"],
                       "metadata": e["metadata"]}
                      for e in payload["examples"]])

    agent = OpsAgent()

    def target(inputs):
        result = agent.run(inputs["question"])
        return {"answer": result["answer"],
                "tools_called": result["tools_called"],
                "plan_kind": result["plan_kind"]}

    def answer_present(run, example):
        answer = (run.outputs or {}).get("answer", "")
        return {"key": "answer_present", "score": bool(answer)}

    results = evaluate(
        target,
        data=DATASET_NAME,
        evaluators=[answer_present],
        experiment_prefix="geothermal-ops-agent",
        client=client,
    )
    print(results)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_export = sub.add_parser("export")
    p_export.add_argument("--out", default=str(DEFAULT_OUT))
    p_export.set_defaults(fn=cmd_export)
    p_run = sub.add_parser("run")
    p_run.set_defaults(fn=cmd_run)
    args = parser.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
