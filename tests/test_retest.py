"""Audit 2026-12-22 re-test: B-4 (collections), C-8 (database of the key), C-18 (keyword columns)."""

from __future__ import annotations

import asyncio
import datetime
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgbhub import client as c
from pgbhub.cli import generate_pydantic_models
from test_client import _FakeResponse, _FakeSyncHttpClient

DOC = {"id": "a/1", "data": {}, "created_at": "", "updated_at": ""}


def answer(method, url, json, headers):
    if url.endswith("/sql"):
        return _FakeResponse(200, {"rows": [{"database": "shop_db"}]})
    if url.endswith("/find"):
        return _FakeResponse(200, {"documents": [DOC]})
    if "/api/v1/projects/" in url:
        return _FakeResponse(200, {"resources": {"database": {"name": "shop_db"}}})
    return _FakeResponse(200, {"document": DOC, "count": 1, "affected_count": 1, "crons": [], "jobs": []})


class _FakeAsync:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def request(self, method, url, json=None, headers=None):
        return _FakeSyncHttpClient().request(method, url, json=json, headers=headers)

    async def get(self, url, headers=None):
        return await self.request("GET", url, headers=headers)


class TestRetest(unittest.TestCase):
    def setUp(self):
        _FakeSyncHttpClient.calls = []
        _FakeSyncHttpClient.responder = staticmethod(answer)
        patch.object(c, "httpx", MagicMock(Client=_FakeSyncHttpClient, AsyncClient=_FakeAsync)).start()
        patch.dict(os.environ, {}, clear=True).start()

    def tearDown(self):
        patch.stopall()

    def seen(self):
        return [f"{x['method']} {urlparse(x['url']).path}" for x in _FakeSyncHttpClient.calls]

    def client(self, cls=c.PGBHubClient, **kwargs):
        return cls(**{"endpoint": "https://api.test", "api_key": "pgb_sec_x", **kwargs})

    EXPECTED = [
        "POST /v1/collections/notes/insert",
        "POST /v1/collections/notes/find",
        "POST /v1/collections/notes/find",
        "PATCH /v1/collections/notes/documents/a%2F1",
        "DELETE /v1/collections/notes/documents/a%2F1",
        "POST /v1/collections/notes/count",
    ]

    def test_collections_use_the_collection_routes(self):
        notes = self.client().collection("notes")
        notes.insert_one({"n": 1})
        notes.find({"n": 1}, sort={"n": -1}, limit=5)
        notes.update_one({"n": 1}, {"n": 2})
        notes.delete_one({"id": "a/1"})
        notes.count()
        self.assertEqual(self.seen(), self.EXPECTED)
        self.assertEqual(_FakeSyncHttpClient.calls[1]["json"], {"filter": {"n": 1}, "sort": {"n": -1}, "limit": 5})
        with self.assertRaises(ValueError):
            notes.delete_one({})

    def test_async_collections(self):
        async def run():
            notes = self.client(c.AsyncPGBHubClient).collection("notes")
            self.assertEqual(await notes.insert_one({"n": 1}), DOC)
            await notes.find({"n": 1})
            await notes.update_one({"n": 1}, {"n": 2})
            await notes.delete_one({"id": "a/1"})
            self.assertEqual(await notes.count(), 1)

        asyncio.run(run())
        self.assertEqual(self.seen(), self.EXPECTED)

    def test_routes_address_the_keys_database(self):
        expected = ["POST /sql"] + [f"GET /api/v1/databases/shop_db/{x}" for x in ("schema.json", "crons", "jobs")]
        client = self.client()
        client.get_schema()
        client.cron.list()
        client.jobs.list()
        self.assertEqual(self.seen(), expected)

        async def run():
            client = self.client(c.AsyncPGBHubClient)
            await client.get_schema()
            await client.cron.list()
            await client.jobs.list()

        _FakeSyncHttpClient.calls = []
        asyncio.run(run())
        self.assertEqual(self.seen(), expected)

    def test_account_key_and_explicit_database(self):
        self.client(api_key="pgb_live_x", project_id="shop").get_schema()
        self.client(database="named").get_schema()
        self.assertEqual(self.seen(), [
            "GET /api/v1/projects/shop",
            "GET /api/v1/databases/shop_db/schema.json",
            "GET /api/v1/databases/named/schema.json",
        ])

    def test_columns_named_like_types_do_not_shadow_them(self):
        types_by_name = {"date": "date", "datetime": "datetime", "str": "str", "int": "int", "list": "list[str]",
                         "Any": "Any", "Optional": "str", "Field": "str", "BaseModel": "str", "ConfigDict": "str",
                         "when": "date", "at": "datetime", "n": "int", "tags": "list[str]", "from": "str"}
        for nullable in (True, False):
            columns = [{"name": n, "type_py": t, "nullable": nullable} for n, t in types_by_name.items()]
            code = generate_pydantic_models({"tables": {"public.log": {"name": "log", "columns": columns}}})
            module = types.ModuleType("models_shadow")
            patch.dict(sys.modules, {module.__name__: module}).start()
            exec(compile(code, "models", "exec"), module.__dict__)
            values = {"date": "2026-01-02", "datetime": "2026-01-02T03:04:05", "str": "s", "int": 1, "list": ["a"],
                      "Any": {}, "Optional": "o", "Field": "f", "BaseModel": "b", "ConfigDict": "c",
                      "when": "2026-01-02", "at": "2026-01-02T03:04:05", "n": 2, "tags": ["t"], "from": "x"}
            row = module.Log.model_validate(values).model_dump(by_alias=True)
            self.assertEqual(row["date"], datetime.date(2026, 1, 2))
            self.assertEqual(row["when"], datetime.date(2026, 1, 2))
            self.assertEqual(row["at"], datetime.datetime(2026, 1, 2, 3, 4, 5))
            self.assertEqual((row["str"], row["int"], row["tags"], row["from"]), ("s", 1, ["t"], "x"))

    def test_keyword_columns_generate_valid_python(self):
        columns = [{"name": n, "type_py": "str", "nullable": n == "from"} for n in ("class", "class_", "from", "_x", "a b", "title")]
        code = generate_pydantic_models({"tables": {"public.none": {"name": "none", "columns": columns}}})
        module = types.ModuleType("models_under_test")
        patch.dict(sys.modules, {module.__name__: module}).start()
        exec(compile(code, "models", "exec"), module.__dict__)
        row = module.None_.model_validate({"class": "a", "class_": "b", "_x": "c", "a b": "d", "title": "e"})
        self.assertEqual(row.model_dump(by_alias=True), {"class": "a", "class_": "b", "from": None, "_x": "c", "a b": "d", "title": "e"})
