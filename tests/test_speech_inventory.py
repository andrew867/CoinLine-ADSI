"""An unmeasured native file cannot satisfy the speech inventory contract."""

import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location('speech_inventory_probe',
                                           Path(__file__).parent / 'speech_x11/probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class SpeechInventoryTests(unittest.TestCase):
    def test_missing_or_placeholder_digest_is_rejected(self):
        for value in (None, 0, '', '0' * 64, 'g' * 64, 'a' * 63):
            with self.subTest(value=value):
                probe.REPORT = {'complete': False}
                inventory = {} if value is None else {'usr/bin/espeak-ng': value}
                with self.assertRaisesRegex(ValueError, 'no usable SHA-256'):
                    probe.expected_digest({'spdx_file_sha256': inventory}, '/usr/bin/espeak-ng')
                self.assertFalse(probe.REPORT['complete'])
                self.assertEqual(probe.REPORT['input_failure'], {
                    'category': 'missing_or_invalid_sha256', 'path': '/usr/bin/espeak-ng'})

    def test_recorded_digest_is_returned_without_replacement(self):
        value = '0123456789abcdef' * 4
        self.assertEqual(probe.expected_digest({'spdx_file_sha256': {'usr/bin/espeak-ng': value}},
                                               '/usr/bin/espeak-ng'), value)


if __name__ == '__main__':
    unittest.main()
