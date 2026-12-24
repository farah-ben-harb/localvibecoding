import asyncio
import os
import unittest
from unittest.mock import patch

from scripts import gateway, iam, postgresql


class IdentityTests(unittest.TestCase):
    def test_scoped_profiles(self):
        for model, rpm, tpm in iam.PROFILES.values():
            self.assertIn(model, gateway.ALIASES)
            self.assertGreater(rpm, 0)
            self.assertGreater(tpm, 0)

    def test_hba(self):
        self.assertEqual(len(postgresql.HBA.splitlines()), 2)
        for entry in postgresql.HBA.splitlines():
            self.assertTrue(entry.endswith("127.0.0.1/32 scram-sha-256"))

    def test_management_rejects_virtual_keys(self):
        async def run():
            sent = []

            async def send(message):
                sent.append(message)

            for path in gateway.ADMIN_ROUTES:
                scope = {"type": "http", "method": "POST", "path": path,
                         "headers": [(b"authorization", b"Bearer virtual")]}
                await gateway.local_only(scope, None, send)
                self.assertEqual(sent[-2]["status"], 401)

        with patch.dict(os.environ, LITELLM_MASTER_KEY="fixture"):
            asyncio.run(run())

    @patch("scripts.iam.master_key", return_value="fixture")
    @patch("scripts.iam.verify", return_value={"key": "virtual"})
    def test_generation_options(self, verify, _):
        self.assertEqual(iam.issue("test", "local-qwen-1.7b", 1, 200), "virtual")
        payload = verify.call_args.args[-1]
        self.assertEqual(payload["models"], ["local-qwen-1.7b"])
        self.assertEqual(payload["rpm_limit"], 1)
        self.assertEqual(payload["tpm_limit"], 200)
        self.assertEqual(payload["max_parallel_requests"], 1)
