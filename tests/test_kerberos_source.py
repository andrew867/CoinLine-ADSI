import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from deploy.krb5.prepare import descriptor_assets, prepare, verify


class KerberosSourceTests(unittest.TestCase):
    def test_missing_changed_and_truncated_inputs_are_rejected(self):
        payload = b'bounded synthetic source input'
        asset = {'name': 'input.tar.gz', 'bytes': len(payload),
                 'sha256': hashlib.sha256(payload).hexdigest()}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / asset['name']
            with self.assertRaisesRegex(ValueError, 'Missing regular'):
                verify(path, asset)
            path.write_bytes(payload)
            verify(path, asset)
            for changed in (b'!' + payload[1:], payload[:-1], payload + b'!'):
                path.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, 'length or digest'):
                    verify(path, asset)

    def test_descriptor_version_assets_and_paths_are_enforced(self):
        header = 'Source: krb5\nVersion: 1.0\nChecksums-Sha256:\n'
        line = ' ' + 'a' * 64 + ' 10 original.tar.gz\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.dsc'
            path.write_text(header + line)
            self.assertEqual(set(descriptor_assets(path, '1.0')), {'original.tar.gz'})
            with self.assertRaisesRegex(ValueError, 'identity differs'):
                descriptor_assets(path, '2.0')
            for content in (header + line + line, header + line.replace('original.tar.gz', '../input')):
                path.write_text(content)
                with self.assertRaisesRegex(ValueError, 'Unsafe or repeated'):
                    descriptor_assets(path, '1.0')

    def test_bad_supplied_input_fails_before_unpacking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            supplied = root / 'inputs'
            supplied.mkdir()
            (supplied / 'source.dsc').write_bytes(b'incorrect')
            metadata = {'assets': [{'name': 'source.dsc', 'bytes': 9, 'sha256': '0' * 64}]}
            with self.assertRaisesRegex(ValueError, 'length or digest'):
                prepare(metadata, root, root / 'attempt', supplied)
            self.assertFalse((root / 'attempt/source').exists())
            with self.assertRaises(FileExistsError):
                prepare(metadata, root, root / 'attempt', supplied)

    def test_checked_in_publisher_patch_bytes_match_pins(self):
        root = Path(__file__).resolve().parents[1] / 'deploy/krb5'
        metadata = json.loads((root / 'source.json').read_text())
        self.assertEqual(metadata['source'], 'krb5')
        self.assertEqual(len(metadata['patches']), 2)
        for patch in metadata['patches']:
            with self.subTest(patch=patch['name']):
                self.assertEqual(hashlib.sha256((root / 'patches' / patch['name']).read_bytes()).hexdigest(),
                                 patch['sha256'])
                self.assertEqual(patch['url'], 'https://github.com/krb5/krb5/commit/' + patch['commit'] + '.diff')


if __name__ == '__main__':
    unittest.main()
