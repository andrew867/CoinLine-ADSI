import hashlib
import io
import tempfile
from pathlib import Path
import tarfile
import unittest

from deploy.source_integrity import check_archive


class SourceIntegrityTests(unittest.TestCase):
    def fixture(self, directory, *, wrong_descriptor=False, missing_payload=False, status='OK', duplicate=False):
        path = directory / 'app.debian-source.tar.gz'
        data = b'synthetic publisher source input'
        digest = hashlib.sha256(data).hexdigest()
        if wrong_descriptor:
            digest = ('0' if digest[0] != '0' else '1') + digest[1:]
        descriptor = f'Source: example\nVersion: 1\nChecksums-Sha256:\n {digest} {len(data)} example.tar.xz\n'.encode()
        entries = [('example/example.dsc', descriptor), ('packages.tsv', b'example\t1\n'),
                   ('source-status.tsv', f'example\t1\t{status}\n'.encode())]
        if not missing_payload:
            entries.append(('example/example.tar.xz', data))
        if duplicate:
            entries.append(entries[-1])
        with tarfile.open(path, 'w:gz') as archive:
            for name, contents in entries:
                entry = tarfile.TarInfo(name)
                entry.size = len(contents)
                archive.addfile(entry, io.BytesIO(contents))
        return path, {'image': 'synthetic@sha256:fixture', 'source_packages': 1,
                      'assets': [{'name': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}]}

    def test_real_archive_and_descriptor_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            path, record = self.fixture(Path(directory))
            result = check_archive(path, record, {('example', '1')})
            self.assertEqual(result['verified_descriptor_assets'], 1)
            self.assertEqual(result['descriptors'], 1)
            self.assertTrue(result['all_descriptor_sizes_and_hashes_match'])
            self.assertTrue(result['installed_source_versions_checked'])

    def test_same_count_wrong_installed_source_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path, record = self.fixture(Path(directory))
            with self.assertRaisesRegex(ValueError, 'exact installed source versions'):
                check_archive(path, record, {('example', '2')})

    def test_outer_archive_tamper_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path, record = self.fixture(Path(directory))
            with path.open('ab') as output:
                output.write(b'changed authenticated archive bytes')
            with self.assertRaisesRegex(ValueError, 'archive differs'):
                check_archive(path, record)

    def test_descriptor_hash_missing_payload_and_status_are_rejected(self):
        for options in ({'wrong_descriptor': True}, {'missing_payload': True}, {'status': 'MISSING'}, {'duplicate': True}):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as directory:
                path, record = self.fixture(Path(directory), **options)
                with self.assertRaises(ValueError):
                    check_archive(path, record)
