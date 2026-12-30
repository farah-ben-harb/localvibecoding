import unittest

from fastapi.testclient import TestClient

from portal.app import app


class PortalTests(unittest.TestCase):
    def test_local_mode(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json(), {"mode": "simulation"})
