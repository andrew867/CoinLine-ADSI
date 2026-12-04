import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from deploy.wheel_sources import classify, digest, download, expected_hash, local_source, retain_notices, supplement_notices


def archive(path, files):
    with tarfile.open(path, 'w:gz') as target:
        for name, text in files.items():
            data = text.encode()
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            target.addfile(entry, io.BytesIO(data))


class NativeSourceTests(unittest.TestCase):
    def test_publisher_and_local_reference_admission(self):
        base = {'name': 'sample', 'version': '1.2.3', 'purl': 'pkg:cargo/sample@1.2.3'}
        self.assertEqual(classify(base), ('crate', 'https://crates.io/api/v1/crates/sample/1.2.3/download'))
        self.assertEqual(classify({**base, 'purl': base['purl'] + '?download_url=file://subcrate'}), ('local', None))
        for suffix in ('?download_url=file:///private', '?download_url=file://../escape', '?download_url=https://example.com/source'):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                classify({**base, 'purl': base['purl'] + suffix})
        with self.assertRaises(ValueError):
            classify({**base, 'purl': 'pkg:cargo/sample@1.2.30'})

    def test_exact_hash_required(self):
        value = 'ab' * 32
        self.assertEqual(expected_hash({'hashes': [{'alg': 'SHA-256', 'content': value}]}), value)
        for values in ([], [{'alg': 'SHA-1', 'content': value}],
                       [{'alg': 'SHA-256', 'content': value}, {'alg': 'SHA-256', 'content': 'cd' * 32}]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                expected_hash({'hashes': values})

    def test_notice_paths_and_nested_text(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            good = root / 'good.tar.gz'
            archive(good, {'sample/LICENSE-MIT': 'Synthetic license', 'sample/vendor/NOTICE.txt': 'Synthetic notice'})
            result = retain_notices(good, root / 'notices')
            self.assertEqual(len(result), 2)
            self.assertEqual((root / 'notices/sample/vendor/NOTICE.txt').read_text(), 'Synthetic notice')
            bad = root / 'bad.tar.gz'
            archive(bad, {'../LICENSE': 'Rejected'})
            with self.assertRaises(ValueError): retain_notices(bad, root / 'bad-notices')
            self.assertFalse((root / 'LICENSE').exists())

    def test_workspace_source_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.tar.gz'
            archive(path, {'source/Cargo.toml': '[workspace.package]\nversion="1.2.3"',
                           'source/sub/Cargo.toml': '[package]\nname="sample"\nversion.workspace=true'})
            self.assertEqual(local_source(path, 'sample', '1.2.3'), 'source/sub/Cargo.toml')
            with self.assertRaises(ValueError): local_source(path, 'sample', '1.2.4')

    def test_download_checksum_rejects_changed_bytes(self):
        class Response:
            status_code = 200
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def raise_for_status(self): pass
            def iter_bytes(self): yield b'changed source'

        class Client:
            def stream(self, *args, **kwargs): return Response()

        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'checksum'):
                download(Client(), 'https://crates.io/api/v1/crates/sample/1.2.3/download',
                         Path(folder) / 'source', hashlib.sha256(b'original source').hexdigest())

    def test_notice_supplement_rejects_wrong_publisher_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'source.tar.gz'
            archive(path, {'sample-1.2.3/.cargo_vcs_info.json': json.dumps({'git': {'sha1': 'a' * 40}}),
                           'sample-1.2.3/Cargo.toml': '[package]\nname="sample"\nversion="1.2.3"\nrepository="https://github.com/example/sample"'})
            lock = {'sample@1.2.3': {'crate_sha256': digest(path), 'vcs_commit': 'b' * 40,
                                   'repository': 'https://github.com/example/sample', 'files': []}}
            with self.assertRaisesRegex(ValueError, 'publisher identity'):
                supplement_notices(None, path, root / 'notices', 'sample', '1.2.3', lock)


if __name__ == '__main__':
    unittest.main()
