"""Migration history must be an exact immutable prefix, not an assumed version."""

import hashlib
import unittest
from unittest.mock import AsyncMock, patch

import psycopg

from coinline_adsi.store import HERE, Store, migration_inventory, migration_plan


class MigrationTests(unittest.IsolatedAsyncioTestCase):
    def test_inventory_hashes_actual_ordered_files(self):
        expected = migration_inventory()
        self.assertEqual(list(expected), sorted(expected))
        self.assertTrue(expected)
        for name, digest in expected.items():
            self.assertEqual(digest, hashlib.sha256((HERE / "migrations" / name).read_bytes()).hexdigest())

    def test_fresh_legacy_prefix_and_repeated_migration(self):
        expected = {"001.sql": "a" * 64, "002.sql": "b" * 64}
        self.assertEqual(migration_plan({}, expected), list(expected))
        self.assertEqual(migration_plan({"001.sql": expected["001.sql"]}, expected), ["002.sql"])
        self.assertEqual(migration_plan(expected, expected), [])

    def test_reject_changed_gap_and_future_migrations(self):
        expected = {"001.sql": "a" * 64, "002.sql": "b" * 64}
        for history in ({"001.sql": "c" * 64}, {"002.sql": expected["002.sql"]},
                        {**expected, "003.sql": "c" * 64}):
            with self.subTest(history=history), self.assertRaises(RuntimeError):
                migration_plan(history, expected)

    async def test_readiness_rejects_incompatible_history(self):
        storage = Store.__new__(Store)
        storage._dsn = "dbname=synthetic"
        storage._expected_migrations = {"001.sql": "a" * 64}
        connection = AsyncMock()
        connection.__aenter__.return_value = connection
        with patch.object(psycopg.AsyncConnection, "connect", new=AsyncMock(return_value=connection)):
            for history in ([], [("001.sql", "b" * 64)], [("001.sql", "a" * 64), ("002.sql", "c" * 64)]):
                connection.execute.return_value.fetchall.return_value = history
                self.assertFalse(await storage.ready())
