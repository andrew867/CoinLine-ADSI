import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from deploy.native_materials import notices, roots, source_archive


class NativeMaterialsTests(unittest.TestCase):
    def test_notice_retention_includes_copyright_and_embedded_readme(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / 'source'
            (source / 'gsm').mkdir(parents=True)
            (source / 'gsm/COPYRIGHT').write_text('Synthetic publisher notice')
            (source / 'README.md').write_text('Synthetic embedded license terms')
            (source / 'code.c').write_text('int example;')
            report = notices({'sdk': source}, base / 'notices')
            self.assertEqual({record['name'] for record in report['files']}, {'sdk/gsm/COPYRIGHT', 'sdk/README.md'})
            self.assertEqual((base / 'notices/sdk/gsm/COPYRIGHT').read_text(), 'Synthetic publisher notice')
            self.assertFalse(report['license_interpretation_approved'])

    def test_generated_executables_are_omitted_and_source_config_remains(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / 'source'
            source.mkdir()
            (source / 'program.c').write_text('int main(void) { return 0; }')
            (source / 'config.status').write_text('Synthetic configuration input')
            (source / 'COPYRIGHT').write_text('Synthetic notice')
            (source / 'program').write_bytes(b'\x7fELF' + bytes(32))
            (source / 'helper.exe').write_bytes(b'MZ' + bytes(32))
            (source / 'lib.a').write_bytes(b'!<arch>\n')
            output = base / 'export.tar.gz'
            report = source_archive({'sdk': source}, output)
            with tarfile.open(output) as archive:
                self.assertEqual(set(archive.getnames()), {'sdk/program.c', 'sdk/config.status', 'sdk/COPYRIGHT'})
            self.assertEqual(set(report['excluded_compiled_files']), {'sdk/program', 'sdk/helper.exe', 'sdk/lib.a'})
            self.assertTrue((source / 'program').exists())
            self.assertFalse(report['distribution_approved'])

    def test_missing_source_and_duplicate_or_escaping_roots_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            with self.assertRaises(FileNotFoundError):
                roots([f'sdk={source / "missing"}'])
            for values in ([f'../sdk={source}'], [f'sdk={source}', f'sdk={source}']):
                with self.subTest(values=values), self.assertRaises(ValueError):
                    roots(values)
