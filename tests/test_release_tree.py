"""Verify that the narrow release source preflight detects synthetic markers."""

import unittest

from deploy.check_release_tree import inspect


class ReleaseTreeTests(unittest.TestCase):
    def test_private_paths(self):
        for path in (".env", "deploy/.env.prod", "fixtures/recording.pcapng", "build/output.txt", "firmware/fixture.bin"):
            self.assertTrue(inspect(path, b""), path)
        self.assertEqual(inspect(".env.example", b"ADSI_KEY="), [])

    def test_credentials(self):
        for marker in (b"BEGIN " + b"PRIVATE KEY", b"ghp_" + b"A" * 40, b"hlf_" + b"a" * 32, b"sk-" + b"B" * 40):
            categories = inspect("test.txt", marker)
            self.assertTrue(categories)
            self.assertNotIn(marker.decode(), " ".join(categories))
