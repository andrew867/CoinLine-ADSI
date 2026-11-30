"""Readiness probes actual dependencies and liveness remains independent."""

import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import psycopg
from fastapi.testclient import TestClient

from coinline_adsi.main import app, health
from coinline_adsi.store import Store
from psycopg_pool import AsyncConnectionPool


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    def test_pool_checks_connections_on_checkout(self):
        with patch("coinline_adsi.store.connection_string", return_value="dbname=synthetic"), \
                patch.object(AsyncConnectionPool, "__init__", return_value=None) as initializer:
            Store()
        self.assertIs(initializer.call_args.kwargs["check"], AsyncConnectionPool.check_connection)

    async def check(self, database, gateway, expected):
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db=database, gateway=gateway)))
        response = await health(request)
        self.assertEqual(response.status_code, 200 if expected else 503)
        self.assertEqual(json.loads(response.body), {"ready": expected})

    async def test_configured_dependencies_and_fixture_only_mode(self):
        await self.check(None, None, True)
        healthy = SimpleNamespace(connected=True)
        unhealthy = SimpleNamespace(connected=False)
        database = SimpleNamespace(ready=AsyncMock(return_value=True))
        await self.check(database, healthy, True)
        database.ready.assert_awaited_once()
        database.ready.reset_mock()
        await self.check(database, unhealthy, False)
        database.ready.assert_not_awaited()
        database.ready.return_value = False
        await self.check(database, healthy, False)
        await self.check(None, healthy, True)

    async def test_database_probe_uses_own_connection_and_queries_schema(self):
        storage = Store.__new__(Store)
        storage._dsn = "dbname=synthetic"
        storage._expected_migrations = {"001.sql": "a" * 64}
        connection = AsyncMock()
        connection.__aenter__.return_value = connection
        connection.execute.return_value.fetchall.return_value = list(storage._expected_migrations.items())
        with patch.object(psycopg.AsyncConnection, "connect", new=AsyncMock(return_value=connection)) as connect:
            self.assertTrue(await storage.ready())
            connect.assert_awaited_once_with(storage._dsn, autocommit=True)
        self.assertEqual([call.args[0] for call in connection.execute.await_args_list],
                         ["SELECT 1 FROM routes LIMIT 0", "SELECT name,sha256 FROM schema_migrations ORDER BY name"])
        connection.__aexit__.assert_awaited_once()

    async def test_connection_errors_schema_errors_and_timeout_fail_readiness(self):
        storage = Store.__new__(Store)
        storage._dsn = "dbname=synthetic"
        storage._expected_migrations = {"001.sql": "a" * 64}
        for error in (psycopg.OperationalError(), OSError()):
            with patch.object(psycopg.AsyncConnection, "connect", new=AsyncMock(side_effect=error)):
                self.assertFalse(await storage.ready())
        connection = AsyncMock()
        connection.__aenter__.return_value = connection
        connection.execute.side_effect = psycopg.errors.UndefinedTable()
        with patch.object(psycopg.AsyncConnection, "connect", new=AsyncMock(return_value=connection)):
            self.assertFalse(await storage.ready())
        connection.__aexit__.assert_awaited_once()

        async def slow(*args, **kwargs):
            await asyncio.sleep(1)

        with patch("coinline_adsi.store.READINESS_TIMEOUT", 0.01), patch.object(psycopg.AsyncConnection, "connect", new=slow):
            self.assertFalse(await storage.ready())

    def test_liveness_has_no_dependency_access(self):
        # The endpoint must work even without running the app's startup hooks.
        response = TestClient(app).get("/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"alive": True})
