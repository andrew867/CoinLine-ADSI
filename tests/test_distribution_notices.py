"""A failed notice file walk must stop before producing a partial archive."""

import subprocess
import unittest

from deploy.distribution import NOTICE_COMMAND


class DistributionNoticeTests(unittest.TestCase):
    def test_failed_python_notice_walk_stops_before_archiving(self):
        command = NOTICE_COMMAND.replace('for root in /usr/local/lib/python*;', 'for root in .;')
        command = command.replace('find "$root" -type f',
                                  'find /coinline-adsi-unavailable-notice-fixture -type f')
        result = subprocess.run(['sh', '-c', command], capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'coinline-adsi-unavailable-notice-fixture', result.stderr)
        self.assertEqual(result.stdout, b'')
