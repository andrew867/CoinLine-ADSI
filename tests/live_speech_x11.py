"""Observe the real speech child in an exact running standard candidate."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.alpha_manifest import sha256
from deploy.bootstrap import isolated_environment
from deploy.init_lab import settings


SELECTED_ENVIRONMENT = ('DISPLAY', 'XAUTHORITY', 'PULSE_SERVER', 'PULSE_CLIENTCONFIG',
                        'PULSE_COOKIE', 'PULSE_RUNTIME_PATH', 'PULSE_STATE_PATH', 'PULSE_CONFIG_PATH',
                        'XDG_RUNTIME_DIR', 'LD_PRELOAD', 'LD_LIBRARY_PATH', 'LD_AUDIT')
STAGE = r'''
import base64, json, pathlib, subprocess, sys
directory = pathlib.Path(sys.argv[1])
directory.mkdir(mode=0o700)
files = json.load(sys.stdin)
assert set(files) == {'probe.py', 'observe.so', 'expected.json'}
for name, data in files.items():
    path = directory / name
    path.write_bytes(base64.b64decode(data, validate=True))
    path.chmod(0o400)
status = pathlib.Path('/proc/self/status').read_text().splitlines()
print(json.dumps({'process': {line.split(':', 1)[0]: line.split(':', 1)[1].strip()
                             for line in status if line.startswith(('Uid:', 'Gid:', 'CapEff:', 'CapBnd:', 'NoNewPrivs:'))}}), flush=True)
result = subprocess.run([sys.executable, str(directory / 'probe.py'), str(directory / 'expected.json'),
                         str(directory / 'observe.so')], timeout=30)
raise SystemExit(result.returncode)
'''


def compile_observer(tools_id, output, report):
    build_name = 'coinline-speech-build-' + secrets.token_hex(6)
    command = ['docker', 'run', '--name', build_name, '--pull', 'never', '--network', 'none',
               '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
               '--memory', '256m', '--cpus', '1', '--tmpfs', '/tmp:rw,nosuid,nodev,size=32m',
               '--mount', f'type=bind,source={ROOT / "tests/speech_x11"},target=/input,readonly',
               '--entrypoint', 'sh', tools_id, '-c',
               'cc -shared -fPIC -Wall -Wextra -Werror -O2 /input/observe.c -ldl -o /tmp/observe.so'
               ' && cc --version >&2 && cat /tmp/observe.so']
    try:
        completed = subprocess.run(command, capture_output=True, timeout=30)
        (output / 'compiler.log').write_bytes(completed.stderr)
        report['compiler_returncode'] = completed.returncode
        report['compiler_log_sha256'] = hashlib.sha256(completed.stderr).hexdigest()
        if completed.returncode:
            # The compiler sees only repository test source and neutral container paths.
            report['compiler_diagnostic'] = completed.stderr.decode('utf-8', errors='replace')[:4096]
            raise RuntimeError('Observer compilation failed; compiler diagnostic retained.')
        assert completed.stdout.startswith(b'\x7fELF') and len(completed.stdout) <= 1_000_000
        observer = output / 'observe.so'
        observer.write_bytes(completed.stdout)
        return observer
    finally:
        state = subprocess.run(['docker', 'inspect', '--format', '{{.State.Running}}', build_name],
                               text=True, capture_output=True, timeout=5)
        if state.returncode == 0 and state.stdout.strip() == 'true':
            subprocess.run(['docker', 'stop', '--time', '3', build_name],
                           check=True, capture_output=True, timeout=7)


def profile(container):
    environment = dict(item.split('=', 1) for item in container['Config']['Env'])
    selected = {name: name in environment for name in SELECTED_ENVIRONMENT}
    assert not any(selected.values()), 'Unsupported speech/display/loader environment.'
    host = container['HostConfig']
    assert not host['Privileged'] and not host.get('CapAdd') and not host.get('Devices') and not host.get('DeviceRequests')
    assert host.get('NetworkMode') != 'host' and host.get('PidMode') != 'host'
    mounts = [{'destination': row['Destination'], 'type': row['Type'], 'rw': row['RW']}
              for row in container['Mounts']]
    assert mounts == [{'destination': '/var/lib/coinline/providers', 'type': 'volume', 'rw': True}], mounts
    return {'selected_environment_presence': selected, 'environment_names': sorted(environment), 'mounts': mounts,
            'executable_search_path_sha256': hashlib.sha256(environment.get('PATH', '').encode()).hexdigest(),
            'configured_user': container['Config']['User'], 'privileged': host['Privileged'],
            'cap_add': host.get('CapAdd'), 'cap_drop': host.get('CapDrop'),
            'devices': host.get('Devices'), 'security_options': host.get('SecurityOpt'),
            'host_network': False, 'host_pid_namespace': False,
            'network_count': len(container['NetworkSettings']['Networks'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--project', required=True)
    parser.add_argument('--env-file', type=Path, required=True)
    parser.add_argument('--tools-image', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,62}', args.project):
        parser.error('Use an explicit Compose project name.')
    args.output.mkdir()
    document = json.loads(args.candidate.read_text(encoding='utf-8'))
    review = json.loads(args.review.read_text(encoding='utf-8'))
    identity = sha256(args.candidate)
    assert review['candidate_sha256'] == identity and review['source_commit'] == document['source_commit']
    component = document['components']['app']
    image = component['repository'] + '@' + component['digest']
    assert review['components']['app']['image'] == image
    spdx_path = args.review.parent / 'app.spdx.json'
    expected_sha = next(row['sha256'] for row in review['components']['app']['assets'] if row['name'] == spdx_path.name)
    assert sha256(spdx_path) == expected_sha
    spdx = json.loads(spdx_path.read_text(encoding='utf-8'))
    expected = {'candidate_sha256': identity, 'image': image, 'spdx_file_sha256': {},
                'audio_source_sha256': hashlib.sha256(subprocess.check_output(
                    ['git', 'show', document['source_commit'] + ':service/coinline_adsi/audio.py'], cwd=ROOT)).hexdigest()}
    for row in spdx['files']:
        for checksum in row.get('checksums', []):
            if checksum['algorithm'] == 'SHA256':
                expected['spdx_file_sha256'][row['fileName']] = checksum['checksumValue']
    env = {**isolated_environment(), **settings(args.env_file)}
    env.update(COMPOSE_FILE=str(ROOT / 'compose.yaml'), COMPOSE_PROJECT_NAME=args.project,
               COMPOSE_ENV_FILES=str(args.env_file.resolve()))
    for name, variable in (('app', 'ADSI_APP_IMAGE'), ('gateway', 'ADSI_GATEWAY_IMAGE'),
                            ('postgres', 'ADSI_POSTGRES_IMAGE')):
        item = document['components'][name]
        env[variable] = item['repository'] + '@' + item['digest']
    container_id = subprocess.check_output(['docker', 'compose', 'ps', '-q', 'app'], cwd=ROOT, env=env, text=True).strip()
    assert container_id and '\n' not in container_id
    def inspect():
        return json.loads(subprocess.check_output(['docker', 'inspect', container_id], text=True))[0]
    container = inspect()
    assert container['Config']['Image'] == image and container['State']['Running']
    assert container['State']['Health']['Status'] == 'healthy'
    report = {'complete': False, 'distribution_approved': False, 'candidate_sha256': identity,
              'source_commit': document['source_commit'],
              'validator_source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'driver_source_sha256': sha256(Path(__file__)),
              'validator_worktree_clean': not bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()),
              'image': image, 'image_store_id': container['Image'], 'profile': profile(container),
              'observer_source_sha256': sha256(ROOT / 'tests/speech_x11/observe.c'),
              'probe_source_sha256': sha256(ROOT / 'tests/speech_x11/probe.py')}
    try:
        report['active_stage'] = 'compile_observer'
        tools_id = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}', args.tools_image], text=True).strip()
        report['compiler_image_store_id'] = tools_id
        build_output = args.output.resolve() / 'compiler'
        build_output.mkdir()
        observer = compile_observer(tools_id, build_output, report)
        report['observer_sha256'] = sha256(observer)
        expected['execution_image'] = container['Config']['Image']
        payload = {'probe.py': (ROOT / 'tests/speech_x11/probe.py').read_bytes(),
                   'observe.so': observer.read_bytes(), 'expected.json': json.dumps(expected).encode()}
        data = json.dumps({name: base64.b64encode(value).decode('ascii') for name, value in payload.items()}).encode()
        target = '/tmp/coinline-speech-' + secrets.token_hex(6)
        report['active_stage'] = 'execute_speech_probe'
        completed = subprocess.run(['docker', 'exec', '-i', '-e', 'PYTHONPATH=/opt/coinline', container_id,
                                    'python', '-c', STAGE, target], input=data, capture_output=True, timeout=40)
        (args.output / 'probe.stdout').write_bytes(completed.stdout)
        (args.output / 'probe.stderr').write_bytes(completed.stderr)
        report['probe_returncode'] = completed.returncode
        if b'\n' in completed.stdout:
            first, rest = completed.stdout.decode('utf-8').split('\n', 1)
            report['actual_process'] = json.loads(first)['process']
            report['observation'] = json.loads(rest)
        assert completed.returncode == 0, 'Actual speech observation failed; retained probe outputs identify the boundary.'
        process = report['actual_process']
        assert process['Uid'].split() == ['10002'] * 4
        result = report['observation']
        assert result['complete'] and result['fixture_image_is_final_candidate']
        assert result['observer_sha256'] == report['observer_sha256']
        assert result['audio_source_sha256'] == expected['audio_source_sha256']
        report['active_stage'] = 'post_identity'
        after = inspect()
        assert after['Config']['Image'] == image and after['Image'] == container['Image']
        assert after['State']['Running'] and after['State']['StartedAt'] == container['State']['StartedAt']
        assert after['State']['Health']['Status'] == 'healthy' and profile(after) == report['profile']
        report['same_healthy_container_after_probe'] = True
        report['active_stage'] = None
        report['complete'] = True
    except Exception as error:
        report['error_type'] = type(error).__name__
        raise
    finally:
        report['limitations'] = ['Observed standard caller/profile only; no general libX11 absence or CVE repair.',
                                 'The exact function/child runs inside the service container; a customer request through live PID 1 is not observed.',
                                 'Explicit disposition and distribution approval remain required.',
                                 'No native, physical or audibility qualification.']
        with (args.output / 'public-report.json').open('x', encoding='utf-8') as output:
            json.dump(report, output, indent=2)


if __name__ == '__main__':
    main()
