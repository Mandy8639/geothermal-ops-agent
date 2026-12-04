"""Feedback -> eval-case loop.

Operator feedback on an agent answer is captured as a *draft* eval case
in eval/feedback_cases.json. Drafts are validated and deduplicated, and
can be promoted into a candidate file for the next dataset freeze. The
frozen golden dataset itself is never mutated by this module — promotion
produces a separate candidate file, and re-freezing (updating the hash
lock) is a deliberate human step.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEEDBACK_PATH = ROOT / "eval" / "feedback_cases.json"

REQUIRED = {"category", "question", "expected"}


def _load(path):
    if Path(path).exists():
        return json.loads(Path(path).read_text())
    return []


def _validate(case):
    missing = REQUIRED - set(case)
    if missing:
        raise ValueError(f"feedback case missing fields: {sorted(missing)}")
    if not isinstance(case["expected"], dict) or not case["expected"]:
        raise ValueError("feedback case 'expected' must be a non-empty object")


def record_feedback(question, category, expected, note="", path=FEEDBACK_PATH):
    """Append one draft eval case derived from operator feedback.
    Returns the stored draft (with its content-hash id)."""
    case = {
        "question": question,
        "category": category,
        "expected": expected,
        "note": note,
        "status": "draft",
    }
    _validate(case)
    case["id"] = "FB-" + hashlib.sha256(
        json.dumps(case, sort_keys=True).encode()).hexdigest()[:10]
    drafts = _load(path)
    if any(d["id"] == case["id"] for d in drafts):
        return {**case, "duplicate": True}
    drafts.append(case)
    Path(path).write_text(json.dumps(drafts, indent=2) + "\n")
    return case


def list_feedback(path=FEEDBACK_PATH):
    return _load(path)


def promote_feedback(out_path, path=FEEDBACK_PATH):
    """Write all validated drafts to a candidate file for the next
    freeze. Returns the number promoted. Does not touch cases.json."""
    drafts = _load(path)
    for d in drafts:
        _validate(d)
    promoted = [{k: v for k, v in d.items() if k not in ("status", "note")}
                for d in drafts]
    Path(out_path).write_text(json.dumps(promoted, indent=2) + "\n")
    return len(promoted)
