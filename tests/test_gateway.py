import json
import unittest
from unittest.mock import patch

from scripts.gateway import allowed_chat
from scripts.check_gateway import TEST, parse_stream, verify


class GatewayTests(unittest.TestCase):
    def test_only_local_text(self):
        self.assertTrue(allowed_chat(json.dumps(TEST)))
        for field in ({"model": "other"}, {"api_base": "http://example.org"},
                      {"messages": [{"role": "user", "content": []}]}, {"tools": []}):
            self.assertFalse(allowed_chat(json.dumps(dict(TEST, **field))))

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
