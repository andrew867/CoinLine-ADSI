"""Verify Compose logging and rotate a finite, isolated diagnostic stream."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
POLICY = {'Type': 'json-file', 'Config': {'max-size': '10m', 'max-file': '3'}}
DEADLINE = None
WRITER = "for index in range(40960): print('ENTRY%05d ' % index + 'x'*1000)\nprint('FINAL40959')"


def run(command, **options):
    remaining = DEADLINE-time.monotonic()
    if remaining <= 0:
        raise TimeoutError('Logging control exhausted its body budget; cleanup reserve remains.')
    return subprocess.run(command, check=True, capture_output=True, text=True,
                          timeout=min(30, remaining), **options).stdout


def cleanup_fixtures(names):
    errors = []
    for name in names:
        try:
            state = subprocess.run(['docker', 'inspect', '--format', '{{.State.Running}}', name],
                                   capture_output=True, text=True, timeout=5)
            if state.returncode == 0 and state.stdout.strip() == 'true':
                subprocess.run(['docker', 'stop', '--time', '1', name], check=True,
                               capture_output=True, timeout=5)
            elif state.returncode != 0:
                errors.append({'fixture': name, 'state': 'unavailable', 'returncode': state.returncode})
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError) as error:
            errors.append({'fixture': name, 'error_type': type(error).__name__, 'state': 'unknown'})
    return errors


def main():
    global DEADLINE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, help='Pinned local Python-capable image; never pulled.')
    parser.add_argument('--project', help='Also inspect actual services of this Compose project.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'(?:[^\s]+@)?sha256:[0-9a-f]{64}', args.image):
        parser.error('Use an immutable local image reference.')
    if args.project and not re.fullmatch('[a-z0-9][a-z0-9_-]{0,62}', args.project):
        parser.error('Use an explicit Compose project name.')
    args.output.mkdir()
    report = {'complete': False, 'observed_at': datetime.now(timezone.utc).isoformat(),
              'image': args.image, 'policy': POLICY, 'generated_payload_bound_bytes': 48*1024*1024,
              'fixture_duration_bound_seconds': 90, 'existing_services_changed': False,
              'limitations': ['Rotation deliberately discards old records from this new synthetic fixture.',
                              'Preserve needed debugging in a separate explicit duration/byte-bounded capture.',
                              'Existing containers and existing log files are not migrated or deleted.']}
    names = []
    started = time.monotonic()
    DEADLINE = started + 65
    try:
        free = shutil.disk_usage(ROOT).free
        report['workspace_disk_free_bytes'] = free
        assert free > 128*1024*1024, 'Insufficient workspace disk margin for finite rotation fixture.'
        config = json.loads(run(['docker', 'compose', '--profile', 'verify', 'config', '--format', 'json'], cwd=ROOT))
        policies = {}
        for name, service in config['services'].items():
            expected = {'driver': 'none'} if name == 'terminal-emu' else {
                'driver': 'json-file', 'options': POLICY['Config']}
            assert service['logging'] == expected, name
            policies[name] = service['logging']
        report['rendered_service_logging'] = policies
        if args.project:
            inspected = {}
            for service in ('app', 'gateway', 'db', 'migrate', 'reference'):
                identity = run(['docker', 'compose', '-p', args.project, '--profile', 'verify',
                                'ps', '-a', '-q', service], cwd=ROOT).strip()
                assert identity and '\n' not in identity, service
                actual = json.loads(run(['docker', 'inspect', '--format', '{{json .HostConfig.LogConfig}}', identity]))
                assert actual == POLICY, service
                inspected[service] = actual
            report['actual_service_logging'] = inspected
        image_id = run(['docker', 'image', 'inspect', '--format', '{{.Id}}', args.image]).strip()
        report['image_store_id'] = image_id
        name = 'coinline-log-rotation-' + secrets.token_hex(6)
        names.append(name)
        isolated = ['docker', 'run', '--pull', 'never', '--network', 'none', '--read-only',
                    '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--cpus', '1', '--memory', '128m',
                    '--log-driver', 'json-file', '--log-opt', 'max-size=10m', '--log-opt', 'max-file=3']
        run([*isolated, '--name', name, '-d', '--entrypoint', 'python', image_id, '-c', WRITER])
        assert run(['docker', 'wait', name]).strip() == '0'
        actual = json.loads(run(['docker', 'inspect', '--format', '{{json .HostConfig.LogConfig}}', name]))
        assert actual == POLICY
        retained = run(['docker', 'logs', name])
        assert len(retained.encode()) <= 32*1024*1024
        indexes = []
        final = False
        for line in retained.splitlines():
            if line.startswith('ENTRY'):
                indexes.append(int(line[5:10]))
            elif line == 'FINAL40959':
                final = True
            else:
                raise AssertionError('Unexpected diagnostic record.')
        assert indexes and min(indexes)>0 and max(indexes)==40959 and final
        report['rotation'] = {'first_retained_index': min(indexes), 'last_retained_index': max(indexes),
                              'final_marker_retained': final, 'older_fixture_records_rotated': True,
                              'retained_payload_bytes': len(retained.encode()),
                              'observation': 'Docker logs API; no daemon log-file access.'}
        report['actual_fixture_logging'] = actual
        report['elapsed_seconds'] = round(time.monotonic()-started, 3)
        assert report['elapsed_seconds'] < 90
        report['complete'] = True
    except Exception as error:
        report['error_type'] = type(error).__name__
        if isinstance(error, subprocess.CalledProcessError):
            report['returncode'] = error.returncode
            report['diagnostic'] = (error.stderr or '')[:2000]
        elif isinstance(error, subprocess.TimeoutExpired):
            report['failed_command'] = error.cmd[:5]
            report['command_timeout_seconds'] = error.timeout
        raise
    finally:
        cleanup = cleanup_fixtures(names)
        report['fixture_containers'] = names
        report['cleanup_errors'] = cleanup
        if cleanup:
            report['complete'] = False
        report['elapsed_with_cleanup_seconds'] = round(time.monotonic()-started, 3)
        (args.output/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        if cleanup and not report.get('error_type'):
            raise RuntimeError('Owned logging fixture cleanup is not verified; retained report is incomplete.')


if __name__ == '__main__':
    main()
