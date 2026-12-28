import json
import unittest
from pathlib import Path

from benchmarks.models.benchmark_runner import (
    OllamaAPIError,
    OllamaClient,
    PromptCase,
    metadata_path,
    ns_to_seconds,
    percentile,
    safe_rate,
    validate_response,
)


class FakeResponse:
    def __init__(self, chunks):
        self.chunks = [json.dumps(chunk).encode("utf-8") + b"\n" for chunk in chunks]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def __iter__(self):
        return iter(self.chunks)


class BenchmarkRunnerTests(unittest.TestCase):
    def test_metadata_paths_exclude_local_directories(self):
        project = Path(__file__).resolve().parents[1]
        self.assertEqual(metadata_path(project / "benchmarks" / "models"), "benchmarks/models")
        self.assertEqual(metadata_path(project.parent / "private"), "<external>")

    def test_nanoseconds_and_rates(self):
        self.assertEqual(ns_to_seconds(1_000_000_000), 1.0)
        self.assertIsNone(ns_to_seconds(None))
        self.assertEqual(safe_rate(20, 2_000_000_000), 10.0)
        self.assertIsNone(safe_rate(20, 0))

    def test_percentile_with_three_samples(self):
        self.assertEqual(percentile([1, 2, 3], 0.5), 2)
        self.assertEqual(percentile([1, 2, 3], 0.95), 2.9)
        self.assertIsNone(percentile([], 0.95))

    def test_streaming_client_collects_visible_chunks_and_native_metrics(self):
        captured = {}

        def opener(request, timeout):
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse([
                {"response": "hello ", "done": False},
                {"thinking": "hidden", "response": "world", "done": False},
                {"response": "", "done": True, "total_duration": 2_000_000_000, "load_duration": 500_000_000, "prompt_eval_count": 4, "prompt_eval_duration": 400_000_000, "eval_count": 2, "eval_duration": 200_000_000},
            ])

        result = OllamaClient(timeout=7, opener=opener).generate("test", "prompt")
        self.assertEqual(result["response_text"], "hello world")
        self.assertEqual(result["thinking_chunks"], 1)
        self.assertTrue(result["ttft_s"] >= 0)
        self.assertEqual(captured["payload"]["think"], False)
        self.assertEqual(captured["payload"]["options"], {"temperature": 0.0, "num_ctx": 2048, "num_predict": 256})
        self.assertEqual(captured["timeout"], 7)

    def test_streaming_error_is_raised(self):
        def opener(request, timeout):
            return FakeResponse([{"error": "model not found", "done": True}])

        with self.assertRaises(OllamaAPIError):
            OllamaClient(opener=opener).generate("missing", "prompt")

    def test_quality_validators_are_deterministic(self):
        cases = json.loads(Path("benchmarks/models/prompts.json").read_text(encoding="utf-8"))
        by_id = {item["id"]: PromptCase(**item) for item in cases}
        ok, _ = validate_response(by_id["logic_reasoning"], "FINAL=9\nIl reste 9 moutons.")
        self.assertTrue(ok)
        bad, detail = validate_response(by_id["devops_local_api"], "docker run -p 11434:11434 image")
        self.assertFalse(bad)
        self.assertIn("powershell_cmdlet", detail)


if __name__ == "__main__":
    unittest.main()
