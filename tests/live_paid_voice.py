"""Qualify a new private ordinary voice peer without changing other services."""

import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def public_summary(report, report_sha256):
    """Keep credentials, channel/network identities and raw logs private."""
    cases = []
    for row in report['probe_cases']:
        actual = row.get('result') or {}
        stream = actual.get('stream') or {}
        cases.append({'case': row['case'], 'exit_code': row['exit_code'],
                      'complete': actual.get('complete', False), 'confirmed': actual.get('confirmed'),
                      'disconnected': actual.get('disconnected'), 'last_status': actual.get('last_status'),
                      'caller_hangup': actual.get('caller_hangup'), 'elapsed_seconds': actual.get('elapsed_seconds'),
                      'audio': actual.get('audio'),
                      'stream': {key: stream[key] for key in ('codec', 'rate', 'tx_payload', 'rx_payload') if key in stream}})
    return {'complete': report['complete'], 'candidate_sha256': report['candidate_sha256'],
            'driver_source_revision': report['source_revision'], 'fixture_sha256': report['fixture_sha256'],
            'base_components': report['base_components'], 'probe_cases': cases,
            'scope': 'Standalone synthetic ordinary SIP voice; no native payment or merchant settlement.',
            'private_report_sha256': report_sha256}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--project', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--probe-image', required=True)
    parser.add_argument('--subnet', required=True, help='An unused private IPv4 /28 on this Docker daemon.')
    args = parser.parse_args()
    if not re.fullmatch(r'coinline-adsi-paid-voice-[a-z0-9-]+', args.project):
        parser.error('Use a new coinline-adsi-paid-voice- project name.')
    subnet = ipaddress.ip_network(args.subnet)
    if subnet.version != 4 or subnet.prefixlen != 28 or not subnet.is_private or subnet.is_loopback:
        parser.error('Select an unused private IPv4 /28.')
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    candidate = json.loads(args.candidate.read_text())
    selected = {key: candidate['components'][key] for key in ('app', 'gateway')}
    images = {key: value['repository'] + '@' + value['digest'] for key, value in selected.items()}
    secrets_file = output / '.env'
    sip_password, ari_password = secrets.token_hex(32), secrets.token_hex(32)
    secrets_file.write_text(f'ADSI_SIP_PASSWORD={sip_password}\nADSI_ARI_PASSWORD={ari_password}\n', encoding='utf-8')
    secrets_file.chmod(0o600)
    scripts = output / 'fixture'
    scripts.mkdir(mode=0o755)
    for name in ('controller.py', 'extensions.conf'):
        shutil.copyfile(ROOT / 'tests/paid_voice' / name, scripts / name)
        (scripts / name).chmod(0o644)
    compose = {'services': {
        'gateway': {'image': images['gateway'], 'pull_policy': 'never',
                    'environment': {'ADSI_SIP_PASSWORD': '${ADSI_SIP_PASSWORD}', 'ADSI_ARI_PASSWORD': '${ADSI_ARI_PASSWORD}'},
                    'volumes': [f'{(scripts / "extensions.conf").as_posix()}:/etc/coinline/extensions-gateway.conf:ro'],
                    'networks': ['lab']},
        'app': {'image': images['app'], 'pull_policy': 'never',
                'command': ['uvicorn', 'controller:app', '--host', '0.0.0.0', '--port', '8080', '--no-access-log'],
                'environment': {'ADSI_ARI_URL': 'http://gateway:8088', 'ADSI_ARI_PASSWORD': '${ADSI_ARI_PASSWORD}',
                                'PYTHONPATH': '/fixture:/opt/coinline', 'PAID_VOICE_MAX_SECONDS': '60'},
                'volumes': [f'{scripts.as_posix()}:/fixture:ro'], 'networks': ['lab'],
                'depends_on': {'gateway': {'condition': 'service_healthy'}}}},
        'networks': {'lab': {'internal': True, 'ipam': {'config': [{'subnet': str(subnet)}]}}}}
    compose_file = output / 'compose.json'
    compose_file.write_text(json.dumps(compose, indent=2), encoding='utf-8')
    environment = {key: value for key, value in os.environ.items() if not key.startswith(('ADSI_', 'COMPOSE_'))}
    command = ['docker', 'compose', '-p', args.project, '--env-file', str(secrets_file), '-f', str(compose_file)]
    report = {'complete': False, 'started_utc': now(), 'project': args.project,
              'source_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'candidate_sha256': digest(args.candidate), 'base_components': selected,
              'fixture_sha256': {name: digest(scripts / name) for name in ('controller.py', 'extensions.conf')},
              'controller_driver_sha256': digest(Path(__file__)), 'probe_cases': []}

    def run(arguments, timeout=180, data=None):
        result = subprocess.run(arguments, input=data, capture_output=True, timeout=timeout, env=environment)
        if result.returncode:
            with (output / 'failed-command-output.log').open('ab') as log:
                log.write(result.stdout + result.stderr)
            result.check_returncode()
        return result

    def app_json(path):
        code = f"import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/{path}',timeout=2).read().decode())"
        return json.loads(run([*command, 'exec', '-T', 'app', 'python', '-c', code]).stdout)

    def channels():
        code = ("import urllib.request,os,base64,json; "
                "u=urllib.request.Request('http://gateway:8088/ari/channels',headers={'Authorization':'Basic '+"
                "base64.b64encode(('coinline:'+os.environ['ADSI_ARI_PASSWORD']).encode()).decode()}); "
                "print(urllib.request.urlopen(u,timeout=2).read().decode())")
        return json.loads(run([*command, 'exec', '-T', 'app', 'python', '-c', code]).stdout)

    def idle():
        end = time.monotonic() + 10
        while True:
            state = app_json('state')
            if state['gateway']['active'] == 0 and channels() == []:
                return state
            assert time.monotonic() < end, 'Voice channels did not clear.'
            time.sleep(.1)

    try:
        existing = run(['docker', 'ps', '-aq', '--filter', f'label=com.docker.compose.project={args.project}']).stdout.strip()
        assert not existing, 'Use a new project; no existing service may be replaced.'
        networks = run(['docker', 'network', 'ls', '-q']).stdout.decode().split()
        for network in json.loads(run(['docker', 'network', 'inspect', *networks]).stdout):
            for allocation in network['IPAM'].get('Config') or []:
                if allocation.get('Subnet'):
                    other = ipaddress.ip_network(allocation['Subnet'])
                    assert other.version != 4 or not subnet.overlaps(other), 'Selected subnet overlaps an existing network.'
        run([*command, 'up', '-d', '--wait', '--wait-timeout', '90'])
        end = time.monotonic() + 30
        while True:
            try:
                if app_json('health')['ready']:
                    break
            except subprocess.CalledProcessError:
                pass
            assert time.monotonic() < end, 'Voice controller not ready.'
            time.sleep(.5)
        containers = {}
        for name in ('app', 'gateway'):
            identifier = run([*command, 'ps', '-q', name]).stdout.decode().strip()
            actual = json.loads(run(['docker', 'inspect', identifier]).stdout)[0]
            containers[name] = {'id': identifier, 'engine_image_id': actual['Image'],
                                'networks': actual['NetworkSettings']['Networks'],
                                'published_ports': actual['NetworkSettings']['Ports']}
        report['containers'] = containers
        network = f'{args.project}_lab'
        address = containers['gateway']['networks'][network]['IPAddress']
        report.update(sip_target=f'sip:3335550124@{address}:5060', network=network,
                      probe_image_id=run(['docker', 'image', 'inspect', args.probe_image, '--format', '{{.Id}}']).stdout.decode().strip())
        for ordinal, (case, extension, mode, wrong) in enumerate([
            ('caller-answer-media-clear', '3335550124', 'caller', False),
            ('unmatched-number', '3335550125', 'reject', False),
            ('member-route-excluded', '6508', 'reject', False),
            ('invalid-credential', '3335550124', 'reject', True),
            ('bounded-server-release', '3335550124', 'watchdog', False)], 1):
            before = app_json('state')
            password = (('0' if sip_password[0] != '0' else '1') + sip_password[1:]) if wrong else sip_password
            env = output / f'.env.probe-{ordinal}'
            env.write_text(f'ADSI_SIP_PASSWORD={password}\n', encoding='utf-8')
            env.chmod(0o600)
            result = subprocess.run(['docker', 'run', '--name', f'{args.project}-probe-{ordinal}', '--network', network,
                                     '--env-file', str(env), args.probe_image, address, extension, mode],
                                    capture_output=True, timeout=90, env=environment)
            (output / f'probe-{ordinal}.stdout').write_bytes(result.stdout)
            (output / f'probe-{ordinal}.stderr').write_bytes(result.stderr)
            row = {'case': case, 'exit_code': result.returncode, 'finished_utc': now()}
            report['probe_cases'].append(row)
            lines = [line for line in result.stdout.decode().splitlines() if line.startswith('{')]
            row['result'] = json.loads(lines[-1]) if lines else None
            assert result.returncode == 0 and row['result']['complete'], f'Failed real SIP case: {case}'
            state = idle()
            row['state_after'] = state
            if mode == 'reject':
                assert len(state['calls']) == len(before['calls']), 'Rejected call reached the voice application.'
                expected = (401, 403) if wrong else (404,)
                assert row['result']['last_status'] in expected, 'Unexpected SIP rejection category.'
            else:
                assert len(state['calls']) == len(before['calls']) + 1
                call = state['calls'][-1]
                assert call['uplink_nonzero_samples'] > 8000 and call['tone_bursts'] >= 1, 'Missing actual bidirectional media.'
                assert any(d['digit'] == '5' for d in call['digits']), 'Actual in-band digit 5 was not detected.'
                assert ('watchdog_utc' in call) == (mode == 'watchdog'), 'Wrong call termination path.'
        receipt = {'project': args.project, 'network': network, 'sip_host': address, 'sip_port': 5060,
                   'sip_extension': '3335550124', 'username': 'lab', 'password_env': 'COINLINE_PAID_SIP_PASSWORD',
                   'aliases': ['13335550124', '3335550124'], 'rtp_range': [18000, 18039],
                   'codec': 'PCMU/8000', 'dtmf_mode': 'inband', 'register': False,
                   'fixture_sha256': report['fixture_sha256'], 'images': report['base_components'],
                   'maximum_voice_seconds': 60, 'native_verified': False}
        (output / '.env.native-co').write_text(f'COINLINE_PAID_SIP_PASSWORD={sip_password}\n', encoding='utf-8')
        (output / '.env.native-co').chmod(0o600)
        (output / 'handoff.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
        report.update(complete=True, finished_utc=now(), fixture_left_ready=True)
    finally:
        (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        summary = public_summary(report, digest(output / 'report.json'))
        (output / 'public-report.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        try:
            (output / 'service.log').write_bytes(run([*command, 'logs', '--no-color']).stdout)
        except subprocess.CalledProcessError:
            pass
    print(f'Actual ordinary SIP voice cases: {len(report["probe_cases"])}; ready peer retained; report {output / "report.json"}')


if __name__ == '__main__':
    main()
