import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from live_sip_app import TerminalCall, TerminalErrors, container_states, terminal_configuration
from live_recovery import recovered_call, recovery_failure, select_restored_project


class RecoveryDiagnosticTests(unittest.TestCase):
    def test_restored_settings_cannot_replace_candidate_image_digests(self):
        images = {name: 'example/' + name.lower() + '@sha256:' + '1' * 64 for name in
                  ('ADSI_APP_IMAGE', 'ADSI_GATEWAY_IMAGE', 'ADSI_TERMINAL_IMAGE', 'ADSI_POSTGRES_IMAGE', 'ADSI_REFERENCE_IMAGE')}
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, images):
            envfile = Path(temporary) / '.env.restored'
            envfile.write_text(''.join(name + '=mutable-local-image\n' for name in images) + 'ADSI_WEB_PORT=28086\n')
            lab = SimpleNamespace(project='synthetic-restored', images=images)
            select_restored_project(lab, envfile)
            self.assertEqual({name: os.environ[name] for name in images}, images)
            self.assertEqual(os.environ['COMPOSE_PROJECT_NAME'], lab.project)
            self.assertEqual(os.environ['COMPOSE_ENV_FILES'], str(envfile.resolve()))
            self.assertEqual(os.environ['ADSI_WEB_PORT'], '28086')

    def test_terminal_pipe_protocol_preserves_marker_display_and_input(self):
        script = ('import json, sys; '
                  'print(json.dumps({"event":"call_start"}), flush=True); '
                  'print(json.dumps({"valid":True,"line":"RECOVERED ALPHA"}), flush=True); '
                  'raise SystemExit(0 if sys.stdin.readline()=="0\\n" else 2)')
        original = subprocess.Popen
        with patch('live_sip_app.subprocess.Popen', side_effect=lambda *args, **kwargs:
                   original([sys.executable, '-c', script], **kwargs)):
            call = TerminalCall('6501')
            try:
                call.display('RECOVERED ALPHA')
                call.press('0')
                self.assertEqual(call.process.wait(timeout=5), 0)
                self.assertTrue(call.finished.wait(5))
                self.assertIsNone(call.reader_error)
            finally:
                if call.process.poll() is None:
                    call.process.terminate()
                    call.process.wait(timeout=5)
                for stream in (call.process.stdin, call.process.stdout, call.process.stderr):
                    stream.close()

    def test_stderr_drain_retains_finite_tail_and_full_stream_hash(self):
        payload = b'x' * 70000 + b' Permission denied PJSIP'
        process = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stderr.buffer.write(sys.stdin.buffer.read())'],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        errors = TerminalErrors()
        reader = threading.Thread(target=errors.read, args=(process.stderr,))
        reader.start()
        process.stdin.write(payload)
        process.stdin.close()
        self.assertEqual(process.wait(timeout=10), 0)
        reader.join(timeout=5)
        self.assertFalse(reader.is_alive())
        process.stderr.close()
        public, tail = errors.snapshot()
        self.assertEqual(tail, payload[-errors.LIMIT:])
        self.assertEqual(public['stream_bytes'], len(payload))
        self.assertEqual(public['stream_sha256'], hashlib.sha256(payload).hexdigest())
        self.assertTrue(public['truncated'])
        self.assertEqual(public['categories_in_retained_tail'], ['permission', 'pjsip'])
        self.assertNotIn('xxxxx', json.dumps(public))

    @patch('live_sip_app.subprocess.run')
    def test_inspection_omits_environment_and_raw_error(self, run):
        row = {'name': '/synthetic-restored-app', 'image': 'example/app@sha256:123', 'project': 'synthetic-restored',
               'state': dict(Status='running', Running=True, ExitCode=0, OOMKilled=False,
                             StartedAt='start', FinishedAt='finish', Error='private-error',
                             Health={'Status':'unhealthy','FailingStreak':2,
                                     'Log':[{'Output':'private-health-command-output'}]}),
               'Env': ['PASSWORD=private-value']}
        run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(row).encode())
        value = container_states(['immutable-id'])
        self.assertTrue(value['containers'][0]['state']['Running'])
        self.assertEqual(value['containers'][0]['health'],
                         {'configured':True,'status':'unhealthy','failing_streak':2})
        self.assertNotIn('private', json.dumps(value))
        self.assertEqual(run.call_args.kwargs['timeout'], 5)
        self.assertEqual(run.call_args.args[0][-1], 'immutable-id')

    @patch('live_sip_app.subprocess.run')
    def test_health_summary_distinguishes_absent_and_malformed_without_raw_output(self, run):
        row={'name':'/synthetic-restored-db','image':'example/db@sha256:123','project':'synthetic-restored',
             'state':dict(Status='running',Running=True,ExitCode=0,OOMKilled=False,StartedAt='start',FinishedAt='finish')}
        run.return_value=SimpleNamespace(returncode=0,stdout=json.dumps(row).encode())
        self.assertEqual(container_states(['immutable-id'])['containers'][0]['health'],{'configured':False})
        for health in ({'Status':'private-status','FailingStreak':0},
                       {'Status':'healthy','FailingStreak':True},'private-health-output'):
            with self.subTest(health=health):
                row['state']['Health']=health
                run.return_value=SimpleNamespace(returncode=0,stdout=json.dumps(row).encode())
                value=container_states(['immutable-id'])
                self.assertEqual(value['containers'][0]['health'],
                                 {'configured':True,'capture_error':'invalid_health_state'})
                self.assertNotIn('private',json.dumps(value))

    @patch('live_sip_app.subprocess.run')
    def test_actual_compose_resolution_records_image_and_project_only(self, run):
        run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps({
            'name': 'synthetic-restored', 'services': {'terminal-emu': {
                'image': 'local-fallback:tag', 'networks': {'lab': {}}, 'environment': {'PASSWORD': 'secret'}}}}).encode())
        self.assertEqual(terminal_configuration(), {'project': 'synthetic-restored',
            'terminal_image': 'local-fallback:tag', 'terminal_networks': ['lab']})
        self.assertEqual(run.call_args.args[0], ['docker', 'compose', '--profile', 'verify', 'config', '--format', 'json'])

    @patch('live_sip_app.subprocess.run', side_effect=subprocess.TimeoutExpired('docker', 5))
    def test_unavailable_container_state_is_explicit(self, run):
        self.assertEqual(container_states(['id']), {'capture_error': 'TimeoutExpired'})

    @patch('live_sip_app.time.monotonic', side_effect=[0, 60])
    def test_original_startup_bound_still_fails_without_marker(self, clock):
        call = TerminalCall.__new__(TerminalCall)
        call.started = Mock()
        call.started.wait.return_value = False
        call.finished = threading.Event()
        with self.assertRaisesRegex(AssertionError, 'container startup bound'):
            call.display('RECOVERED ALPHA')

    @patch('live_recovery.container_states', return_value={'containers': []})
    @patch('live_recovery.subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=b'app-id gateway-id db-id'))
    def test_restored_project_evidence_is_written_before_cleanup(self, run, states):
        lab = SimpleNamespace(project='synthetic-restored', compose=['docker', 'compose', '-p', 'synthetic-restored'],
                              environment={}, images={'ADSI_TERMINAL_IMAGE': 'example/terminal@sha256:123'})
        handset = Mock()
        handset.diagnostics.return_value = {'call_start_observed': False}
        handset.errors.snapshot.return_value = ({}, b'private terminal stderr')
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            recovery_failure(lab, handset, output, 'first_restored_call')
            report = json.loads((output / 'failure-diagnostics.json').read_text())
            self.assertEqual(report['project'], 'synthetic-restored')
            self.assertEqual(report['expected_terminal_image'], lab.images['ADSI_TERMINAL_IMAGE'])
            self.assertNotIn('private terminal stderr', json.dumps(report))
            self.assertEqual((output / 'terminal-stderr.private.log').read_bytes(), b'private terminal stderr')
        self.assertIn('synthetic-restored', run.call_args.args[0])
        self.assertEqual(states.call_args.args[0], ['app-id', 'gateway-id', 'db-id'])

    @patch('live_recovery.recovery_failure', side_effect=OSError('diagnostic unavailable'))
    @patch('live_recovery.terminal')
    def test_diagnostic_failure_cannot_replace_original_call_failure(self, terminal, record):
        original = AssertionError('original missing screen')
        handset = terminal.return_value.__enter__.return_value
        handset.display.side_effect = original
        with self.assertRaises(AssertionError) as observed:
            recovered_call(Mock(), Path('unused'), 'first_restored_call')
        self.assertIs(observed.exception, original)

    def test_reader_failure_finishes_instead_of_waiting_for_startup_timeout(self):
        call = TerminalCall.__new__(TerminalCall)
        call.process = SimpleNamespace(stdout=io.StringIO('{invalid-json}\n'))
        call.reader_error = None
        call.finished = threading.Event()
        call.messages = Mock()
        call._read()
        self.assertTrue(call.finished.is_set())
        self.assertEqual(call.reader_error, 'JSONDecodeError')


if __name__ == '__main__':
    unittest.main()
