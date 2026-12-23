"""Which host serves which route: a project's own address serves auth, storage,
mail, functions and SQL; data, actions, schema and management routes are only
served by the shared API host."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgbhub import client as c
from test_client import _FakeResponse, _FakeSyncHttpClient


class TestHosts(unittest.TestCase):
    def setUp(self):
        _FakeSyncHttpClient.calls = []
        _FakeSyncHttpClient.responder = staticmethod(
            lambda *a, **k: _FakeResponse(200, {"rows": [], "actions": [], "jobs": [], "crons": []}))
        patch.object(c, "httpx", MagicMock(Client=_FakeSyncHttpClient)).start()
        patch.dict(os.environ, {}, clear=True).start()

    def tearDown(self):
        patch.stopall()

    def hosts(self, client, *calls):
        _FakeSyncHttpClient.calls = []
        for call in calls:
            try:
                call(client)
            except Exception:
                pass
        return [urlparse(x["url"]).netloc for x in _FakeSyncHttpClient.calls]

    def test_project_defaults_reach_the_api(self):
        for kwargs in ({"project_id": "shop"}, {"endpoint": "https://shop.pgbhub.app"}):
            client = c.PGBHubClient(api_key="pgb_pub_k", **kwargs)
            self.assertEqual(
                self.hosts(client,
                           lambda x: x.table("users").find(),
                           lambda x: x.invoke_action("saveUser", {}),
                           lambda x: x.get_schema(),
                           lambda x: x.cron.list(),
                           lambda x: x.auth.get_settings()),
                ["console.pgbhub.com"] * 4 + ["shop.pgbhub.app"],
            )
            self.assertEqual(client.endpoint, "https://shop.pgbhub.app")
            self.assertEqual(c.AsyncPGBHubClient(**kwargs).api_endpoint, "https://console.pgbhub.com")

    def test_other_endpoints_and_overrides(self):
        self.assertEqual(c.PGBHubClient(endpoint="http://localhost:4000").api_endpoint, "http://localhost:4000")
        self.assertEqual(c.PGBHubClient(endpoint="https://web.ct.pgbhub.app").api_endpoint, "https://web.ct.pgbhub.app")
        os.environ["PGBHUB_PROJECT_DOMAIN"] = "example.test"
        self.assertEqual(c.PGBHubClient(project_id="shop").api_endpoint, "https://shop.example.test")
        os.environ["PGBHUB_API_URL"] = "http://api.local/"
        self.assertEqual(c.PGBHubClient(project_id="shop").api_endpoint, "http://api.local")
