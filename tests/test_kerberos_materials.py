import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from deploy.kerberos_materials import digest, inputs, unpack, validate


class KerberosMaterialsTests(unittest.TestCase):
    def fixture(self, root):
        project, image = root / 'project', root / 'image'
        build = project / 'deploy/krb5'
        build.mkdir(parents=True)
        (project / 'LICENSE').write_text('Synthetic project licence\n')
        (build / 'build.py').write_text('# Synthetic build input\n')
        source = image / 'source'
        source.mkdir(parents=True)
        (image / 'build-info').mkdir()
        assets = {}
        for name, payload in (('krb5_1.0.orig.tar.gz', b'original source'),
                              ('krb5_1.0-1+test1.debian.tar.xz', b'synthetic packaging')):
            (source / name).write_bytes(payload)
            assets[name] = {'name': name, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
        metadata = {'version': '1.0-1', 'backport_version': '1.0-1+test1', 'patches': [],
                    'assets': [assets['krb5_1.0.orig.tar.gz']]}
        (build / 'source.json').write_text(json.dumps(metadata))
        receipt = build / 'qualified-libraries.json'
        receipt.write_text(json.dumps({'library_sha256': {'synthetic.so': 'a' * 64}}))
        descriptor = source / 'krb5_1.0-1+test1.dsc'
        descriptor.write_text('Source: krb5\nVersion: 1.0-1+test1\nChecksums-Sha256:\n' + ''.join(
            ' ' + row['sha256'] + ' ' + str(row['bytes']) + ' ' + name + '\n' for name, row in assets.items()))
        information = image / 'build-info/krb5_1.0-1+test1_amd64.buildinfo'
        information.write_text('Format: 1.0\nSource: krb5\nVersion: 1.0-1+test1\n')
        manifest = {'source_version': metadata['version'], 'backport_version': metadata['backport_version'],
                    'patches': [], 'build_inputs': {name: digest(path) for name, path in inputs(project).items()},
                    'component_receipt_sha256': digest(receipt), 'libraries': {'synthetic.so': 'a' * 64},
                    'descriptor_sha256': digest(descriptor), 'descriptor_assets': assets,
                    'build_info': {'name': information.name, 'sha256': digest(information)}}
        (image / 'build-manifest.json').write_text(json.dumps(manifest))
        return project, image, manifest

    def test_exact_actual_source_information_and_inputs_are_joined(self):
        with tempfile.TemporaryDirectory() as location:
            project, image, manifest = self.fixture(Path(location))
            self.assertEqual(validate(image, project), manifest)
            for name, expected in manifest['build_inputs'].items():
                self.assertEqual(digest(image / 'build-input' / name), expected)

    def test_changed_actual_source_information_and_expected_inputs_are_rejected(self):
        for changed in ('source', 'build-info', 'expected-input', 'descriptor'):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as location:
                project, image, manifest = self.fixture(Path(location))
                target = {'source': image / 'source/krb5_1.0.orig.tar.gz',
                          'build-info': image / 'build-info' / manifest['build_info']['name'],
                          'expected-input': project / 'deploy/krb5/build.py',
                          'descriptor': image / 'source/krb5_1.0-1+test1.dsc'}[changed]
                target.write_bytes(b'!' + target.read_bytes()[1:])
                with self.assertRaises(ValueError):
                    validate(image, project)

    def test_extra_actual_source_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as location:
            project, image, _ = self.fixture(Path(location))
            (image / 'source/extra.txt').write_text('unrecorded')
            with self.assertRaisesRegex(ValueError, 'Unexpected or missing'):
                validate(image, project)

    def test_image_tar_paths_types_and_duplicates_are_rejected(self):
        for names, kind in ((['../outside'], 'file'), (['/absolute'], 'file'),
                            (['source/..\\..\\outside'], 'file'), (['source/C:outside'], 'file'),
                            (['source/link'], 'link'), (['source/a', 'source/a'], 'file')):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as location:
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w') as archive:
                    for name in names:
                        entry = tarfile.TarInfo(name)
                        if kind == 'link':
                            entry.type = tarfile.SYMTYPE
                            entry.linkname = '/outside'
                            archive.addfile(entry)
                        else:
                            entry.size = 1
                            archive.addfile(entry, io.BytesIO(b'a'))
                stream.seek(0)
                with self.assertRaises(ValueError):
                    unpack(stream, Path(location))


if __name__ == '__main__':
    unittest.main()
