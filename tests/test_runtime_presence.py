import json
import re
import subprocess
import unittest
from unittest.mock import patch

from deploy.runtime_presence import PROBE, collect, parse


class RuntimePresenceTests(unittest.TestCase):
    def test_incomplete_or_empty_evidence_cannot_be_read_as_absence(self):
        for value in (b'', b'[packages]\n[files]\n[end]\n',
                      b'[packages]\nlibacl1\t1\tacl\t1\tinstalled\n[files]\n'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value)

    def test_library_observation_survives_missing_server_executable(self):
        result = parse(b'[packages]\nlibacl1\t2.3.1-3\tacl\t2.3.1-3\tinstalled\n'
                       b'[files]\n/usr/lib/x86_64-linux-gnu/libgssrpc.so.4.2\n[end]\n')
        self.assertEqual(result['matching_files'], ['/usr/lib/x86_64-linux-gnu/libgssrpc.so.4.2'])
        self.assertEqual(result['packages'][0]['source'], 'acl')
        self.assertNotIn('disposition', result)

    def test_mutable_reference_is_rejected_before_container_execution(self):
        with patch('deploy.runtime_presence.subprocess.run') as run, self.assertRaises(ValueError):
            collect('example/app:latest', 'a' * 40)
        run.assert_not_called()

    def test_wrong_source_stops_before_any_container_execution(self):
        inspected = subprocess.CompletedProcess([], 0, json.dumps([{'Config': {'Labels': {
            'org.opencontainers.image.revision': 'b' * 40}}}]).encode())
        with patch('deploy.runtime_presence.subprocess.run', return_value=inspected) as run, self.assertRaisesRegex(ValueError, 'revision'):
            collect('example/app@sha256:' + 'c' * 64, 'a' * 40)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][:3], ['docker', 'image', 'inspect'])

    def test_failed_file_walk_cannot_be_reported_as_component_absence(self):
        script = re.sub(r'^dpkg-query.*$', lambda _: "printf 'libacl1\\t1\\tacl\\t1\\tinstalled\\n'", PROBE, flags=re.M)
        script = script.replace('find /usr/lib /lib /usr/local/lib /usr/bin /usr/sbin /usr/share',
                                'find /coinline-adsi-unavailable-presence-fixture')
        result = subprocess.run(['sh', '-c', script], capture_output=True, timeout=5)
        self.assertIn(b'[files]', result.stdout)
        self.assertNotEqual(result.returncode, 0)
        with self.assertRaises(ValueError):
            parse(result.stdout)


if __name__ == '__main__':
    unittest.main()
