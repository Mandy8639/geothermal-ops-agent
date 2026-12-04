import json
import shutil
from pathlib import Path

import pytest

from app import feedback
from eval.run_eval import CASES_PATH, HASH_PATH, TamperError, check_hash

ROOT = Path(__file__).resolve().parent.parent


def test_frozen_dataset_hash_verifies():
    digest = check_hash()
    assert len(digest) == 64


def test_one_byte_tamper_aborts(tmp_path):
    tampered = tmp_path / "cases.json"
    data = bytearray(CASES_PATH.read_bytes())
    data[100] ^= 0x01  # flip one byte
    tampered.write_bytes(bytes(data))
    with pytest.raises(TamperError):
        check_hash(tampered, HASH_PATH)


def test_dataset_shape():
    cases = json.loads(CASES_PATH.read_text())
    assert len(cases) == 48
    cats = {c["category"] for c in cases}
    assert cats == {"retrieval", "graph_grounding", "semantic_metric",
                    "tool_use", "faithfulness", "safety_gating"}


def test_feedback_loop_records_dedups_and_promotes(tmp_path):
    store = tmp_path / "feedback_cases.json"
    case = feedback.record_feedback(
        "What is the flow decline for GEO-05?", "semantic_metric",
        {"rows": {"GEO-05": -1.34}}, path=store)
    assert case["status"] == "draft"
    again = feedback.record_feedback(
        "What is the flow decline for GEO-05?", "semantic_metric",
        {"rows": {"GEO-05": -1.34}}, path=store)
    assert again.get("duplicate") is True
    assert len(feedback.list_feedback(path=store)) == 1
    out = tmp_path / "candidate.json"
    assert feedback.promote_feedback(out, path=store) == 1
    promoted = json.loads(out.read_text())
    assert promoted[0]["category"] == "semantic_metric"
    # promotion must not touch the frozen dataset
    assert check_hash()  # still verifies


def test_feedback_validation_rejects_incomplete(tmp_path):
    with pytest.raises(ValueError):
        feedback.record_feedback("q?", "retrieval", {}, path=tmp_path / "f.json")
