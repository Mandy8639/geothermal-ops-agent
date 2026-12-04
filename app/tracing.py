"""Per-run tracing + cost/latency accounting.

The agent is deterministic and local: it calls no external LLM, so the
model cost of every run is exactly $0.00. Token estimates are the
character-based estimate of the context the agent assembled (chars/4),
reported so the observability shape matches a hosted-LLM deployment.
Latency is measured with a monotonic clock per tool call.
"""
import time


class Tracer:
    def __init__(self):
        self.steps = []
        self._t0 = time.perf_counter()

    def step(self, tool, detail, context_chars=0):
        now = time.perf_counter()
        self.steps.append({
            "tool": tool,
            "detail": detail,
            "latency_ms": 0.0,  # filled by finish_step pattern below
            "context_chars": context_chars,
            "_t": now,
        })
        return len(self.steps) - 1

    def finish(self, idx):
        now = time.perf_counter()
        self.steps[idx]["latency_ms"] = round((now - self.steps[idx]["_t"]) * 1000.0, 3)
        del self.steps[idx]["_t"]

    def summary(self):
        total_chars = sum(s["context_chars"] for s in self.steps)
        return {
            "steps": [
                {k: v for k, v in s.items() if not k.startswith("_")}
                for s in self.steps
            ],
            "total_latency_ms": round((time.perf_counter() - self._t0) * 1000.0, 3),
            "est_context_tokens": int(total_chars / 4),
            "model_cost_usd": 0.0,
        }
