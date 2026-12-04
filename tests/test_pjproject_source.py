import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from deploy.asterisk.fetch_source import fetch, metadata


def fixture(root):
    payload = b'synthetic upstream source archive'
    value = {'name': 'pjproject-2.17.tar.bz2', 'version': '2.17', 'upstream_commit': 'a' * 40,
             'url': 'https://raw.githubusercontent.com/asterisk/third-party/' + 'a' * 40 + '/pjproject/2.17/pjproject-2.17.tar.bz2',
             'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'md5': hashlib.md5(payload).hexdigest()}
    paths = [root / name for name in ('metadata.json', 'versions.mak', 'source.md5')]
    paths[0].write_text(json.dumps(value))
    paths[1].write_text('PJPROJECT_VERSION=2.17\n')
    paths[2].write_text(value['md5'] + '  ' + value['name'] + '\n')
    return payload, value, paths


class PjprojectSourceTests(unittest.TestCase):
    def test_publisher_and_original_upstream_checksum_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, value, paths = fixture(root)
            self.assertEqual(metadata(*paths), value)
            paths[2].write_text('b' * 32 + '  ' + value['name'])
            with self.assertRaisesRegex(ValueError, 'original Asterisk checksum'):
                metadata(*paths)
            _, value, paths = fixture(root)
            value['url'] = 'https://example.invalid/archive'
            paths[0].write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, 'publisher'):
                metadata(*paths)
            _, value, paths = fixture(root)
            paths[1].write_text('PJPROJECT_VERSION=2.18\n')
            with self.assertRaisesRegex(ValueError, 'version'):
                metadata(*paths)

    def test_invalid_bytes_never_reach_the_expected_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, value, _ = fixture(root)
            destination = root / value['name']
            def download(command, **kwargs):
                Path(command[command.index('--output') + 1]).write_bytes(b'incorrect response')
                return subprocess.CompletedProcess(command, 0, b'{"http_code":200,"content_type":"text/html"}')
            log = io.StringIO()
            with patch('deploy.asterisk.fetch_source.subprocess.run', side_effect=download) as run, \
                 patch('deploy.asterisk.fetch_source.time.sleep'), redirect_stdout(log), self.assertRaisesRegex(ValueError, 'expected identities'):
                fetch(value, destination)
            self.assertEqual(run.call_count, 3)
            self.assertFalse(destination.exists())
            records = [json.loads(line) for line in log.getvalue().splitlines()]
            self.assertTrue(all(not r['verified'] and r['content_type'] == 'text/html' for r in records))
            self.assertNotIn('incorrect response', log.getvalue())
            self.assertEqual(len(list(root.glob('*.attempt-*'))), 3)

    def test_verified_bytes_are_installed_with_both_hashes_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload, value, paths = fixture(root)
            value = metadata(*paths)
            def download(command, **kwargs):
                Path(command[command.index('--output') + 1]).write_bytes(payload)
                return subprocess.CompletedProcess(command, 0, b'{"http_code":200,"content_type":"application/octet-stream"}')
            with patch('deploy.asterisk.fetch_source.subprocess.run', side_effect=download), redirect_stdout(io.StringIO()):
                fetch(value, root / value['name'])
            self.assertEqual((root / value['name']).read_bytes(), payload)

    def test_each_identity_field_is_enforced_independently(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload, value, _ = fixture(root)
            def download(command, **kwargs):
                Path(command[command.index('--output') + 1]).write_bytes(payload)
                return subprocess.CompletedProcess(command, 0, b'{"http_code":200,"content_type":"application/octet-stream"}')
            for field in ('bytes', 'sha256', 'md5'):
                folder = root / field
                folder.mkdir()
                invalid = {**value, field: value[field] + 1 if field == 'bytes' else '0' * len(value[field])}
                with self.subTest(field=field), patch('deploy.asterisk.fetch_source.subprocess.run', side_effect=download), \
                     patch('deploy.asterisk.fetch_source.time.sleep'), redirect_stdout(io.StringIO()), \
                     self.assertRaises(ValueError):
                    fetch(invalid, folder / value['name'])
                self.assertFalse((folder / value['name']).exists())


if __name__ == '__main__':
    unittest.main()
