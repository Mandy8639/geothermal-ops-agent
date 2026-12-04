"""Offline tests for the LangSmith integration: gating must be a no-op
without a key, and the dataset export must work without the SDK."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import app.langsmith_tracing as lt  # noqa: E402


def _clear_env(monkeypatch):
    for var in ("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY", "LANGCHAIN_TRACING_V2"):
        monkeypatch.delenv(var, raising=False)


def test_disabled_without_key(monkeypatch):
    _clear_env(monkeypatch)
    assert lt.api_key_present() is False
    assert lt.langsmith_enabled() is False
    assert lt.get_client() is None


def test_traceable_is_identity_when_disabled(monkeypatch):
    _clear_env(monkeypatch)

    @lt.traceable(name="anything", run_type="chain")
    def fn(x):
        return x + 1

    assert fn(41) == 42

    @lt.traceable
    def bare(x):
        return x * 2

    assert bare(21) == 42


def test_key_without_tracing_flag_stays_disabled(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LANGSMITH_API_KEY", "test-key")
    assert lt.api_key_present() is True
    assert lt.tracing_requested() is False
    assert lt.langsmith_enabled() is False


def test_dataset_export_shape():
    langsmith_eval = importlib.import_module("langsmith_eval")
    payload = langsmith_eval.build_dataset()
    assert payload["name"] == "geothermal-ops-golden"
    assert len(payload["examples"]) == 48
    first = payload["examples"][0]
    assert set(first) == {"inputs", "outputs", "metadata"}
    assert "question" in first["inputs"]
    assert "expected" in first["outputs"]
    assert first["metadata"]["case_id"]
    assert first["metadata"]["category"]
