import json
import unittest
from unittest.mock import patch

from scripts.gateway import ALIASES
from scripts.agent_protocol import CHAT, MESSAGES, prepare, visible_event
from scripts.check_gateway import TEST, parse_stream, verify


class GatewayTests(unittest.TestCase):
    def test_stream_first_visible_event(self):
        self.assertFalse(visible_event(b'data: {"type":"message_start"}'))
        self.assertFalse(visible_event(b'data: {"choices":[{"delta":{"role":"assistant"}}]}'))
        self.assertTrue(visible_event(b'data: {"choices":[{"delta":{"tool_calls":[{}]}}]}'))
        self.assertTrue(visible_event(b'data: {"type":"content_block_delta","delta":{"text":"OK"}}'))

    def test_only_local_text(self):
        self.assertEqual(prepare(json.dumps(TEST), CHAT, ALIASES)["model"], TEST["model"])
        for field in ({"model": "other"}, {"api_base": "http://example.org"},
                      {"messages": [{"role": "user", "content": [{"type":"image_url"}]}]},
                      {"tools": [{"type": "web_search"}]}):
            with self.assertRaises(ValueError):
                prepare(json.dumps(dict(TEST, **field)), CHAT, ALIASES)

    def test_messages_and_limits(self):
        body = {"model": "local-qwen-4b", "max_tokens": 4000, "output_config": {"effort": "low"},
                "messages": [{"role": "user", "content": "Test"}, {"role": "system", "content": "Local"}]}
        data = prepare(json.dumps(body), MESSAGES, ALIASES)
        self.assertEqual(data["max_tokens"], 256)
        self.assertEqual(data["system"][0]["text"], "Local")
        for field in ("api_base", "api_key", "custom_llm_provider", "fallbacks", "extra_body"):
            with self.assertRaises(ValueError):
                prepare(json.dumps(dict(body, **{field: "test"})), MESSAGES, ALIASES)

    def test_stream_options_are_bounded(self):
        body = dict(TEST, stream=True, stream_options={"include_usage": True})
        self.assertEqual(prepare(json.dumps(body), CHAT, ALIASES), body)
        for field in ({"stream": "true"}, {"stream_options": None}, {"stream_options": {"include_usage": 1}},
                      {"stream_options": {"include_usage": True, "extra_body": {}}}):
            with self.assertRaises(ValueError):
                prepare(json.dumps(dict(body, **field)), CHAT, ALIASES)

    def test_stream_requires_visible_content_and_end(self):
        message = b'data: {"choices":[{"delta":{"content":"OK"}}]}\n'
        end = b"data: [DONE]\n"
        self.assertEqual(parse_stream([message, end]), 1)
        for incomplete in ([message], [end]):
            with self.assertRaises(ValueError):
                parse_stream(incomplete)

    @patch("scripts.check_gateway.request")
    def test_rejects_unexpected_success(self, request):
        request.return_value = (200, None, 1)
        with self.assertRaises(RuntimeError):
            verify("/v1/models", "simulation", expected=(401, 403))
