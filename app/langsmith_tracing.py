"""Optional LangSmith tracing for the agent (Tier A integration).

Fully env-gated and optional:

- Tracing is enabled only when LANGCHAIN_TRACING_V2 is truthy AND an
  API key is present (LANGSMITH_API_KEY or LANGCHAIN_API_KEY) AND the
  `langsmith` SDK is installed.
- With no key (the default), `traceable` is an identity decorator and
  the agent runs exactly as before — offline, stdlib-only, $0.

Execution against a real LangSmith workspace waits for Mani's own API
key; see scripts/langsmith_eval.py. No LangSmith run is claimed anywhere
in this repo until that script has actually been run with a key.
"""
import os

_TRUTHY = {"1", "true", "yes", "on"}


def api_key_present():
    return bool(os.environ.get("LANGSMITH_API_KEY")
                or os.environ.get("LANGCHAIN_API_KEY"))


def tracing_requested():
    return os.environ.get("LANGCHAIN_TRACING_V2", "").lower() in _TRUTHY


def langsmith_enabled():
    """True only if tracing was requested, a key exists, and the SDK
    is importable."""
    if not (tracing_requested() and api_key_present()):
        return False
    try:
        import langsmith  # noqa: F401
    except ImportError:
        return False
    return True


def traceable(*dargs, **dkwargs):
    """Drop-in replacement for langsmith.traceable that degrades to an
    identity decorator when LangSmith is not enabled."""
    if langsmith_enabled():
        from langsmith import traceable as _ls_traceable
        return _ls_traceable(*dargs, **dkwargs)

    def decorator(fn):
        return fn

    if dargs and callable(dargs[0]) and not dkwargs:
        return dargs[0]
    return decorator


def get_client():
    """Return a LangSmith Client when enabled, else None."""
    if not langsmith_enabled():
        return None
    from langsmith import Client
    return Client()
