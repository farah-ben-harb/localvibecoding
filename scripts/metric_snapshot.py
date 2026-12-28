"""Transfer only bounded numeric LiteLLM counters to the local exporter."""
import json
import math
import os

from prometheus_client import REGISTRY

MODELS = ("local-qwen-1.7b", "local-qwen-4b")
METRICS = {"litellm_input_tokens_metric_total": "input", "litellm_output_tokens_metric_total": "output"}


def tokens(registry=REGISTRY):
    values = {}
    for metric in registry.collect():
        for sample in metric.samples:
            if sample.name not in METRICS or set(sample.labels) != {"requested_model"}:
                continue
            model = sample.labels["requested_model"]
            if model in MODELS and math.isfinite(sample.value) and 0 <= sample.value <= 2**53:
                values.setdefault(model, {})[METRICS[sample.name]] = sample.value
    return values


class Publisher:
    def __init__(self, state):
        self.path = state / "gateway-tokens.json"
        self.previous = None

    def update(self):
        current = tokens()
        if current == self.previous:
            return
        pending = self.path.with_suffix(".pending")
        pending.write_text(json.dumps({"pid": os.getpid(), "tokens": current}), encoding="utf-8")
        pending.replace(self.path)
        self.previous = current
