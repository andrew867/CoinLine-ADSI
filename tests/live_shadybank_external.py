"""Qualify authenticated SIP banking against a fresh released synthetic service."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.alpha_manifest import sha256
from deploy.recovery import Lab, write_private
from live_extra_services import press
from live_shadybank import enter
from live_sip_app import terminal


TLS_PROBE = '''
import asyncio, os, httpx, json, socket, sys
from coinline_adsi.providers import Providers
async def main():
    p=Providers()
    hostname_control=len(sys.argv)==2 and sys.argv[1]=='hostname'
    host=socket.gethostbyname('bank-member') if hostname_control else 'bank-member'
    try:
        try:
            r=await p.client.get('https://'+host+':8443/api/member/balance',
                headers={'X-Shadybank-Member-Key':os.environ['ADSI_SHADYBANK_SERVICE_KEY']},timeout=5)
            print(json.dumps({'status':r.status_code}))
        except httpx.ConnectError as e:
            if hostname_control:
                reason=str(e)
                print(json.dumps({'hostname_rejected':'CERTIFICATE_VERIFY_FAILED' in reason and
                    ('IP address mismatch' in reason or 'Hostname mismatch' in reason)}))
            else:
                print(json.dumps({'certificate_rejected':'CERTIFICATE_VERIFY_FAILED' in str(e)}))
    finally: await p.client.aclose()
asyncio.run(main())
'''


def certificates(directory):
    now = datetime.now(timezone.utc)
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Synthetic ADSI bank test CA')])
    ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5))
          .not_valid_after(now + timedelta(days=2)).add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), False)
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), False)
          .sign(ca_key, hashes.SHA256()))
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'bank-member')]))
            .issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('bank-member'), x509.DNSName('localhost')]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.KeyUsage(True, False, True, False, False, False, False, False, False), True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), False)
            .sign(ca_key, hashes.SHA256()))
    write_private(directory / 'server.key', key.private_bytes(serialization.Encoding.PEM,
                  serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    (directory / 'server.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (directory / 'ca.pem').write_bytes(ca.public_bytes(serialization.Encoding.PEM))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--project', required=True)
    parser.add_argument('--env-file', type=Path, required=True)
    parser.add_argument('--bank-source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    lock = json.loads((ROOT / 'deploy/shadybank-contract.json').read_text())
    bank_root = args.bank_source.resolve()
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=bank_root, text=True).strip()
    if revision != lock['commit']:
        parser.error('Select the exact released bank source.')
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=bank_root, text=True).strip():
        parser.error('The released bank checkout must be clean.')
    lab = Lab(args.project, args.env_file, args.candidate)
    runner_commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if runner_commit != lab.commit or subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip():
        parser.error('Commit the exact runner/candidate source before qualification.')
    runtime = dict(item.split('=', 1) for item in lab.container('app')['Config']['Env'])
    if (lab.container('app')['Config']['Image'] != lab.images['ADSI_APP_IMAGE'] or
        any(runtime.get(k) == '1' for k in ('ADSI_PRIVATE_BALANCES', 'ADSI_LOCAL_PRIVATE_CALLS', 'ADSI_LOCAL_BANK_ENROLLMENT')) or
        runtime.get('ADSI_SHADYBANK_MODE') == 'live'):
        parser.error('An idle synthetic standard candidate without an external bank is required.')
    for service, variable in (('gateway', 'ADSI_GATEWAY_IMAGE'), ('db', 'ADSI_POSTGRES_IMAGE')):
        if lab.container(service)['Config']['Image'] != lab.images[variable]:
            parser.error('The complete selected service set must match the candidate.')
    channels = lab.run('exec', '-T', 'gateway', 'asterisk', '-C', '/run/asterisk/asterisk.conf', '-rx', 'core show channels count')
    if b'0 active channels' not in channels:
        parser.error('The selected candidate must be idle.')
    bank_project = args.project + '-bank'
    existing = lab.run('docker', 'ps', '-aq', '--filter', f'label=com.docker.compose.project={bank_project}', direct=True)
    volumes = lab.run('docker', 'volume', 'ls', '-q', '--filter', f'label=com.docker.compose.project={bank_project}', direct=True)
    if existing.strip() or volumes.strip() or args.output.exists():
        parser.error('Use a new private output directory and fresh dedicated bank project.')
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    scripts, tls = output / 'scripts', output / 'tls'
    scripts.mkdir(mode=0o755)
    tls.mkdir(mode=0o700)
    shutil.copyfile(ROOT / 'tests/external_bank_fixture.py', scripts / 'fixture.py')
    (scripts / 'fixture.py').chmod(0o644)
    certificates(tls)
    report = {'candidate_only': True, 'complete': False, 'source_commit': lab.commit, 'candidate_sha256': sha256(args.candidate),
              'bank_commit': revision, 'bank_version': lock['version'], 'results': {},
              'components': {key: value['digest'] for key, value in json.loads(args.candidate.read_text())['components'].items()},
              'active_stage': 'released_fixture_start',
              'limitations': ['Standalone synthetic bank service only; native bridge is not qualified.']}
    # No inherited bank configuration or shared bank is selected by this fixture.
    env = {k: v for k, v in lab.environment.items() if not k.startswith('SHADYBANK_')}
    env.update(SHADYBANK_DB_PASSWORD=secrets.token_hex(32), SHADYBANK_MEMBER_SERVICE_KEY=secrets.token_hex(32))
    bank_env = output / '.env.bank'
    write_private(bank_env, ''.join(f'{k}={env[k]}\n' for k in ('SHADYBANK_DB_PASSWORD', 'SHADYBANK_MEMBER_SERVICE_KEY')).encode())
    config = {'services': {
        'api-endpoint': {'image': bank_project + '-api', 'ports': [],
                         'build': {'labels': {'org.opencontainers.image.revision': revision}},
                         'environment': {'SHADYBANK_ALLOW_LEGACY_TRACKS': '0'},
                         'volumes': [f'{scripts.as_posix()}:/fixture:ro', 'shadybank-demo-receipts:/app/demo-receipts']},
        'member-tls': {'image': lab.images['ADSI_APP_IMAGE'], 'user': '0',
                       'entrypoint': ['python', '/fixture/fixture.py', 'serve'],
                       'volumes': [f'{scripts.as_posix()}:/fixture:ro', f'{tls.as_posix()}:/tls:ro'],
                       'networks': {'default': {}, 'adsi': {'aliases': ['bank-member']}},
                       'depends_on': ['api-endpoint'],
                       'healthcheck': {'test': ['CMD', 'python', '-c', "import ssl,urllib.request,urllib.error; c=ssl.create_default_context(cafile='/tls/ca.pem');\ntry: urllib.request.urlopen('https://localhost:8443/api/member/balance',context=c,timeout=2)\nexcept urllib.error.HTTPError as e: assert e.code==401\nelse: raise SystemExit(1)"],
                                       'interval': '2s', 'timeout': '3s', 'retries': 20}}},
              'networks': {'adsi': {'external': True, 'name': lab.config()['networks']['lab']['name']}}}
    # Compose sequence merge cannot clear published ports with an empty list.
    # This exact private overlay explicitly replaces that one API port mapping.
    override = output / 'bank-compose.yaml'
    override.write_text('services:\n  api-endpoint:\n    ports: !override []\n', encoding='utf-8')
    extra = output / 'bank-compose.json'
    extra.write_text(json.dumps(config), encoding='utf-8')
    bank_compose = ['docker', 'compose', '-p', bank_project, '--env-file', str(bank_env),
                    '-f', str(bank_root / 'docker-compose.yml'), '-f', str(bank_root / 'docker-compose.demo.yml'),
                    '-f', str(extra), '-f', str(override), '--profile', 'demo']

    def bank(*command, data=None):
        result = subprocess.run([*bank_compose, *command], input=data, capture_output=True,
                                cwd=bank_root, env=env, timeout=600)
        if result.returncode:
            number = len(list(output.glob('bank-command-*.log'))) + 1
            write_private(output / f'bank-command-{number}.log', result.stdout + result.stderr)
            text = (result.stdout + result.stderr).decode(errors='replace').lower()
            report['bank_command_failure'] = {'exit_code': result.returncode,
                'categories': [label for label, marker in (('container_unhealthy', 'unhealthy'),
                    ('build_failed', 'failed to solve'), ('bind_conflict', 'already allocated'),
                    ('pull_failed', 'pull access denied')) if marker in text]}
            raise subprocess.CalledProcessError(result.returncode, [*bank_compose, *command])
        return result.stdout

    def bank_state():
        identifiers = subprocess.run([*bank_compose, 'ps', '-aq'], cwd=bank_root, env=env,
                                     capture_output=True, text=True, timeout=15).stdout.split()
        if not identifiers:
            return []
        inspected = subprocess.run(['docker', 'inspect', *identifiers], capture_output=True,
                                   text=True, timeout=15, check=True)
        result = []
        for container in json.loads(inspected.stdout):
            state = container['State']
            health = state.get('Health', {})
            messages = '\n'.join(item.get('Output', '') for item in health.get('Log', [])).lower()
            result.append({'service': container['Config']['Labels'].get('com.docker.compose.service'),
                           'status': state['Status'], 'exit_code': state['ExitCode'], 'health': health.get('Status'),
                           'health_categories': [label for label, marker in (
                               ('certificate_validation', 'certificate_verify_failed'),
                               ('missing_ca_key_usage', 'key usage'), ('missing_authority_identifier', 'authority key'),
                               ('connection_refused', 'connectionrefused'), ('permission_denied', 'permissionerror')) if marker in messages]})
        return result

    def helper(mode, values):
        return json.loads(bank('exec', '-T', '-e', 'SHADYBANK_DEMO_SEED=1', 'api-endpoint', 'python',
                               '/fixture/fixture.py', mode, data=json.dumps(values).encode()))

    def passed(name):
        report['results'][name] = 'PASS'
        print('External synthetic bank:', name, 'passed.', flush=True)

    original_compose, original_env = list(lab.compose), dict(lab.environment)
    changed = False
    failed = False
    original_process_env = dict(os.environ)

    def terminal_environment(overlay=None):
        os.environ.update(lab.environment)
        os.environ.update(COMPOSE_PROJECT_NAME=args.project, COMPOSE_ENV_FILES=str(args.env_file.resolve()),
                          COMPOSE_FILE=os.pathsep.join((str(ROOT / 'compose.yaml'), *((str(overlay),) if overlay else ()))),
                          ADSI_ENV_FILE=str(args.env_file.resolve()))

    try:
        bank('up', '-d', '--build', '--wait', 'db', 'redis', 'api-endpoint', 'member-tls')
        api_id = bank('ps', '-q', 'api-endpoint').decode().strip()
        api_image = json.loads(lab.run('docker', 'inspect', api_id, direct=True))[0]
        assert api_image['Config']['Labels']['org.opencontainers.image.revision'] == revision
        report['bank_api_image_id'] = api_image['Image']
        pins = {label + '_pin': f'{secrets.randbelow(10**8):08d}' for label in ('source', 'recipient', 'locked')}
        receipt = helper('provision', pins)
        write_private(output / 'private-member-receipt.json', json.dumps({**receipt, **pins}).encode())
        assert Decimal(receipt['opening_balance']) == Decimal('20.00')
        before = helper('witness', receipt)
        assert before['member_transfers'] == 0
        passed('released_seed_and_real_postgres_redis')
        report['active_stage'] = 'actual_client_tls'
        ca_path = lab.run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'python',
                          lab.images['ADSI_APP_IMAGE'], '-c', 'import certifi;print(certifi.where())', direct=True).decode().strip()
        roots = lab.run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'cat',
                       lab.images['ADSI_APP_IMAGE'], ca_path, direct=True)
        trusted = output / 'trusted-roots.pem'
        trusted.write_bytes(roots + b'\n' + (tls / 'ca.pem').read_bytes())
        trusted.chmod(0o644)
        lab.environment.update(ADSI_SHADYBANK_MODE='live', ADSI_SHADYBANK_URL='https://bank-member:8443',
                               ADSI_SHADYBANK_SERVICE_KEY=env['SHADYBANK_MEMBER_SERVICE_KEY'])
        # Test negative trust before replacing only the candidate's CA file.
        rejected = json.loads(lab.run('exec', '-T', '-e', 'ADSI_SHADYBANK_SERVICE_KEY',
                                     'app', 'python', '-', data=TLS_PROBE.encode()))
        assert rejected == {'certificate_rejected': True}
        client_override = output / 'client-compose.json'
        client_override.write_text(json.dumps({'services': {'app': {'volumes': [f'{trusted.as_posix()}:{ca_path}:ro']}}}), encoding='utf-8')
        lab.compose.extend(('-f', str(client_override)))
        changed = True
        lab.run('up', '-d', '--no-deps', '--no-build', '--force-recreate', '--wait', 'app')
        assert json.loads(lab.run('exec', '-T', 'app', 'python', '-', data=TLS_PROBE.encode())) == {'status': 401}
        passed('untrusted_ca_rejected_and_actual_client_verified_tls')
        # The same trusted peer has DNS names in its certificate, not an IP SAN.
        # A successful trusted request above separates hostname rejection from
        # a missing CA or an unavailable endpoint.
        assert json.loads(lab.run('exec', '-T', 'app', 'python', '-', 'hostname',
                                 data=TLS_PROBE.encode())) == {'hostname_rejected': True}
        passed('trusted_ca_wrong_hostname_rejected_by_actual_client')
        report['active_stage'] = 'actual_sip_member_workflow'
        terminal_environment(client_override)

        @contextmanager
        def member(label):
            with terminal('6508') as call:
                call.display('SHADYBANK', timeout=60)
                enter(call, receipt['accounts'][label]['pan'], 'MEMBER PIN')
                enter(call, pins[label + '_pin'], 'SHADYBANK')
                yield call
                press(call, 'k6', 'GOODBYE')
                assert call.process.wait(timeout=20) == 0
                trace = json.dumps(call.trace)
                assert all(value not in trace for value in pins.values())
                assert all(row['pan'] not in trace for row in receipt['accounts'].values())

        def balance(call, values):
            time.sleep(.8)
            call.press('k1')
            call.display('BALANCE', timeout=30, lines=['BALANCE', f"SB {Decimal(values['balance']):.2f}",
                                                    'Available', f"SB {Decimal(values['available']):.2f}"])

        def activity(call, title, amount):
            press(call, 'k2', title)
            event = next(event for event in reversed(call.trace) if event.get('line') == title)
            assert event['lines'][2] == f'SB {amount:.2f}'

        with member('source') as call:
            balance(call, before['accounts']['source'])
            press(call, 'k6', 'SHADYBANK')
            for confirm in (False, True):
                press(call, 'k4', 'TRANSFER')
                enter(call, receipt['accounts']['recipient']['pan'], 'TRANSFER AMOUNT')
                enter(call, '125', 'CONFIRM TRANSFER')
                if confirm:
                    press(call, 'k1', 'TRANSFER POSTED')
                    press(call, 'k6', 'SHADYBANK')
                else:
                    press(call, 'k6', 'SHADYBANK')
                    assert helper('witness', receipt) == before
            expected_source = {key: str(Decimal(value) - Decimal('1.25')) for key, value in before['accounts']['source'].items()}
            balance(call, expected_source)
            press(call, 'k6', 'SHADYBANK')
            activity(call, 'ACTIVITY 1/2', Decimal('-1.25'))
            press(call, 'k6', 'SHADYBANK')
            press(call, 'k3', 'PENDING HOLDS')
            press(call, 'k6', 'SHADYBANK')
        after = helper('witness', receipt)
        assert after['member_transfers'] == 1
        for label, delta in (('source', Decimal('-1.25')), ('recipient', Decimal('1.25'))):
            for field in ('balance', 'available'):
                assert Decimal(after['accounts'][label][field]) == Decimal(before['accounts'][label][field]) + delta
        with member('recipient') as call:
            balance(call, after['accounts']['recipient'])
            press(call, 'k6', 'SHADYBANK')
            activity(call, 'ACTIVITY 1/1', Decimal('1.25'))
            press(call, 'k6', 'SHADYBANK')
        passed('actual_sip_cancel_confirm_balances_history_holds_private_trace')
        report['active_stage'] = 'pin_rejection_and_cooldown'

        def reject(pan, pin):
            with terminal('6508') as call:
                call.display('SHADYBANK', timeout=60)
                enter(call, pan, 'MEMBER PIN')
                enter(call, pin, 'LOGIN FAILED')
                event = next(event for event in reversed(call.trace) if event.get('line') == 'LOGIN FAILED')
                view = {key: event[key] for key in ('lines', 'softkeys', 'mode')}
                press(call, 'k6', 'GOODBYE')
                assert call.process.wait(timeout=20) == 0
                return view
        wrong = '00000000' if pins['locked_pin'] != '00000000' else '11111111'
        rejection = reject(receipt['unknown_pan'], wrong)
        for _ in range(3):
            assert reject(receipt['accounts']['locked']['pan'], wrong) == rejection
        passed('generic_rejection_and_cross_call_cooldown')
        report['active_stage'] = 'persistent_state_restart'
        bank('stop', 'api-endpoint', 'member-tls')
        bank('restart', 'db', 'redis')
        bank('up', '-d', '--no-build', '--wait', 'db', 'redis', 'api-endpoint', 'member-tls')
        lab.run('up', '-d', '--no-deps', '--no-build', '--force-recreate', '--wait', 'app')
        assert helper('witness', receipt) == after
        assert reject(receipt['accounts']['locked']['pan'], pins['locked_pin']) == rejection
        with member('source') as call:
            balance(call, after['accounts']['source'])
            press(call, 'k6', 'SHADYBANK')
            activity(call, 'ACTIVITY 1/2', Decimal('-1.25'))
            press(call, 'k6', 'SHADYBANK')
        passed('bank_and_app_restart_retained_ledger_and_pin_gate')
    except BaseException as error:
        failed = True
        report['failure_category'] = type(error).__name__
        try:
            report['bank_state_at_failure'] = bank_state()
        except Exception as probe_error:
            report['bank_state_at_failure'] = type(probe_error).__name__
        raise
    finally:
        cleanup = []
        try:
            if changed:
                lab.compose, lab.environment = original_compose, original_env
                lab.run('up', '-d', '--no-deps', '--no-build', '--force-recreate', '--wait', 'app')
                terminal_environment()
                with terminal('6501') as call:
                    call.display('COINLINE INFOLINE', timeout=60)
                    time.sleep(.8)
                    call.press('0')
                    assert call.process.wait(timeout=20) == 0
                passed('standard_configuration_and_actual_infoline_restored')
        except BaseException as error:
            cleanup.append(type(error).__name__)
        try:
            bank('stop')
        except BaseException as error:
            cleanup.append(type(error).__name__)
        finally:
            os.environ.clear()
            os.environ.update(original_process_env)
            report['cleanup_errors'] = cleanup
            report['complete'] = not failed and not cleanup
            if report['complete']:
                report['active_stage'] = None
            (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        if cleanup and not failed:
            raise RuntimeError('The external bank fixture did not restore its standard service.')
    print('External synthetic bank qualification completed; native admission remains a separate gate.')


if __name__ == '__main__':
    main()
