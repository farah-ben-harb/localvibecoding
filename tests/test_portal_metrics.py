import asyncio
import unittest

from monitoring.portal_metrics import Instrumented, Metrics


class MetricsTests(unittest.TestCase):
    def test_sse_and_bounded_dimensions(self):
        async def handler(scope, receive, send):
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", b"text/event-stream")],
                }
            )
            for part in (
                b'data: {"choices":[{"delta":{"content":"private',
                b' text"}}]}\n\n',
                b'data: {"usage":{"prompt_tokens":12,"completion_tokens":3}}\n\n',
            ):
                await send(
                    {"type": "http.response.body", "body": part, "more_body": True}
                )
            await send({"type": "http.response.body", "body": b"data: [DONE]\n\n"})

        metrics = Metrics()

        async def send(message):
            pass

        instrumented = Instrumented(handler, metrics)
        with self.assertLogs("portal.metrics", level="INFO") as logs:
            asyncio.run(
                instrumented(
                    {"type": "http", "path": "/v1/chat/completions"}, None, send
                )
            )
        self.assertNotIn("private", str(logs.output))
        metrics.record("/private", 429, 0.3)
        output = metrics.export().decode()
        self.assertIn('portal_first_token_seconds_count{route="chat"} 1.0', output)
        self.assertIn('portal_tokens_total{direction="output"} 3.0', output)
        self.assertIn('portal_requests_total{route="other",status="429"} 1.0', output)
        self.assertNotIn(
            "private", output.lower().replace("private service availability", "")
        )

    def test_missing_gpu_and_unavailable_redis(self):
        metrics = Metrics()
        metrics.sample({"portal": lambda: True, "unknown": lambda: True}, {})
        output = metrics.export().decode()
        self.assertIn('portal_service_up{service="portal"} 1.0', output)
        self.assertIn('portal_redis_ok{check="coordination"} 0.0', output)
        self.assertNotIn("unknown", output)
        self.assertNotIn("portal_gpu_percent{", output)
