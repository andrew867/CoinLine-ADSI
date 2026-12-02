"""A cleanup timeout must preserve the original failed control and its receipt."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location('logging_control', Path(__file__).parent/'live_logging.py')
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


class LoggingControlTests(unittest.TestCase):
    def test_wait_and_cleanup_timeout_preserve_report_and_original_error(self):
        config = json.dumps({'services': {'app': {'logging': {
            'driver': 'json-file', 'options': {'max-size': '10m', 'max-file': '3'}}}}})
        original = subprocess.TimeoutExpired(['docker', 'wait', 'fixture'], 30)
        cleanup = subprocess.TimeoutExpired(['docker', 'inspect', 'fixture'], 5)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'result'
            arguments = ['live_logging.py', '--image', 'sha256:'+'a'*64, '--output', str(output)]
            with patch.object(sys, 'argv', arguments), patch.object(control, 'run', side_effect=[
                    config, 'sha256:'+'b'*64, 'fixture', original]), patch.object(
                    control.subprocess, 'run', side_effect=cleanup):
                with self.assertRaises(subprocess.TimeoutExpired) as raised:
                    control.main()
            self.assertIs(raised.exception, original)
            report = json.loads((output/'report.json').read_text(encoding='utf-8'))
            self.assertFalse(report['complete'])
            self.assertEqual(report['failed_command'], ['docker', 'wait', 'fixture'])
            self.assertEqual(report['command_timeout_seconds'], 30)
            self.assertEqual(report['cleanup_errors'][0]['error_type'], 'TimeoutExpired')
            self.assertEqual(report['cleanup_errors'][0]['state'], 'unknown')


if __name__ == '__main__':
    unittest.main()
