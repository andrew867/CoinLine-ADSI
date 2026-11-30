import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

from deploy.oci_bundle import pack, restore, sha, unpack, validate_directory, validate_layout


INDEX = 'application/vnd.oci.image.index.v1+json'
MANIFEST = 'application/vnd.oci.image.manifest.v1+json'


def fixture(root):
    layout = root / 'app'
    blobs = layout / 'blobs/sha256'
    blobs.mkdir(parents=True)

    def blob(data, kind):
        value = data if isinstance(data, bytes) else json.dumps(data, separators=(',', ':')).encode()
        digest = hashlib.sha256(value).hexdigest()
        path = blobs / digest
        if not path.exists(): path.write_bytes(value)
        return {'mediaType': kind, 'digest': 'sha256:' + digest, 'size': len(value)}

    config = blob({}, 'application/vnd.oci.image.config.v1+json')
    layer = blob(b'synthetic layer', 'application/vnd.oci.image.layer.v1.tar+gzip')
    image = blob({'schemaVersion': 2, 'mediaType': MANIFEST, 'config': config, 'layers': [layer]}, MANIFEST)
    attestation = blob({'schemaVersion': 2, 'mediaType': MANIFEST, 'config': config,
                        'layers': [blob(b'synthetic provenance', 'application/vnd.in-toto+json')]}, MANIFEST)
    top = blob({'schemaVersion': 2, 'mediaType': INDEX, 'manifests': [image, attestation]}, INDEX)
    (layout / 'oci-layout').write_text(json.dumps({'imageLayoutVersion': '1.0.0'}))
    (layout / 'index.json').write_text(json.dumps({'schemaVersion': 2, 'mediaType': INDEX, 'manifests': [top]}))
    (root / 'source.tar.gz').write_bytes(b'synthetic source inventory')
    candidate = {'candidate_only': True, 'candidate_version': 1, 'source_commit': 'a' * 40,
                 'source_bundle': {'name': 'source.tar.gz', 'sha256': sha(root / 'source.tar.gz')}, 'runtime_inventory': {},
                 'components': {'app': {'repository': '127.0.0.1:25000/test/app', 'digest': top['digest'],
                                       'platforms': [{'os': 'linux', 'architecture': 'amd64', 'digest': image['digest']}]}}}
    (root / 'candidate.json').write_text(json.dumps(candidate))
    inventory(root)
    return candidate['components']['app'], layer['digest'], attestation['digest']


def inventory(root):
    files = {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p)}
             for p in root.rglob('*') if p.is_file() and p.name != 'bundle.json'}
    (root / 'bundle.json').write_text(json.dumps({'bundle_version': 1, 'candidate_only': True,
        'candidate_sha256': sha(root / 'candidate.json'), 'files': files}))


def raw_tar(root, archive):
    with tarfile.open(archive, 'w') as target:
        for p in root.rglob('*'):
            if p.is_file(): target.add(p, arcname=p.relative_to(root).as_posix())


class OciBundleTests(unittest.TestCase):
    def test_roundtrip_preserves_index_and_attestation(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            root = parent / 'source'
            root.mkdir()
            component, _, attestation = fixture(root)
            archive = parent / 'bundle.tar'
            digest = pack(root, archive)
            restored, graphs = unpack(archive, digest, parent / 'restored')
            self.assertEqual(restored['components']['app']['digest'], component['digest'])
            self.assertIn(attestation, graphs['app'])
            self.assertEqual(sha(root / 'candidate.json'), sha(parent / 'restored/candidate.json'))

    def test_missing_blob_prevents_any_import(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            root = parent / 'source'
            root.mkdir()
            _, layer, _ = fixture(root)
            # A correctly checksummed container archive can still be incomplete.
            (root / 'app/blobs/sha256' / layer.split(':')[1]).rename(parent / 'retained-layer')
            inventory(root)
            archive = parent / 'missing.tar'
            raw_tar(root, archive)
            args = argparse.Namespace(archive=archive, sha256=sha(archive), output=parent / 'import',
                registry='127.0.0.1:25002/restored', registry_container='owned-registry', endpoint_port=5000)
            before_import = Mock()
            with patch('deploy.oci_bundle.copier') as copier, self.assertRaisesRegex(ValueError, 'blob'):
                restore(args, before_import)
            copier.assert_not_called()
            before_import.assert_not_called()

    def test_corrupt_blob_and_orphan_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            component, layer, _ = fixture(root)
            path = root / 'app/blobs/sha256' / layer.split(':')[1]
            original = path.read_bytes()
            path.write_bytes(b'x' * len(original))
            with self.assertRaisesRegex(ValueError, 'blob'): validate_layout(root / 'app', component)
            path.write_bytes(original)
            extra = root / 'app/blobs/sha256' / ('b' * 64)
            extra.write_bytes(b'orphan')
            with self.assertRaisesRegex(ValueError, 'orphaned'): validate_layout(root / 'app', component)

    def test_archive_paths_links_and_duplicate_case(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for number, kind in enumerate(('path', 'link', 'duplicate', 'device-name', 'trailing-dot', 'wildcard', 'empty-part')):
                archive = root / f'{number}.tar'
                with tarfile.open(archive, 'w') as target:
                    name = {'path': '../escape', 'device-name': 'NUL', 'trailing-dot': 'app./index.json',
                            'wildcard': 'app/*', 'empty-part': 'app//index.json'}.get(kind, 'bundle.json')
                    info = tarfile.TarInfo(name)
                    if kind == 'link':
                        info.type = tarfile.SYMTYPE
                        info.linkname = '/outside'
                    else:
                        info.size = 2
                    target.addfile(info, None if kind == 'link' else io.BytesIO(b'{}'))
                    if kind == 'duplicate':
                        info = tarfile.TarInfo('BUNDLE.JSON')
                        info.size = 2
                        target.addfile(info, io.BytesIO(b'{}'))
                with self.subTest(kind=kind), self.assertRaises(ValueError):
                    unpack(archive, sha(archive), root / f'out-{number}')
                self.assertFalse((root / f'out-{number}').exists())

    def test_archive_and_sidecar_integrity(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            root = parent / 'source'
            root.mkdir()
            fixture(root)
            archive = parent / 'bundle.tar'
            digest = pack(root, archive)
            with archive.open('ab') as output: output.write(b'changed transport')
            with self.assertRaisesRegex(ValueError, 'checksum'): unpack(archive, digest, parent / 'out')
            (root / 'source.tar.gz').write_bytes(b'changed source')
            inventory(root)
            with self.assertRaisesRegex(ValueError, 'sidecar'): validate_directory(root)


if __name__ == '__main__':
    unittest.main()
