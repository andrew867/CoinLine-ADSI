"""Actual bootstrap and SIP workflows inside the isolated restoration daemon."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

ROOT = Path('/work/source')
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from deploy.alpha_manifest import candidate_images
from deploy.init_lab import settings


def main():
    os.chdir(ROOT)
    candidate = Path('/work/candidate.json')
    envfile = Path('/work/private/.env.candidate')
    envfile.parent.mkdir(mode=0o700)
    report = {'candidate_only': True, 'complete': False, 'results': {}}
    output = Path('/work/rehearsal-report.json')

    def run(*args):
        value = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=600)
        with Path('/work/workflow-commands.log').open('ab') as log:
            log.write(('COMMAND ' + ' '.join(args) + '\n').encode())
            log.write(value.stdout + value.stderr + b'\n')
        value.check_returncode()
        return value.stdout

    def passed(name):
        report['results'][name] = 'PASS'
        output.write_text(json.dumps(report, indent=2))
        print('Independent OCI restoration:', name, 'passed.', flush=True)

    try:
        images, revision = candidate_images(candidate, ROOT, 'standard', 'linux/amd64')
        report['source_commit'] = revision
        require_empty = []
        for image in images.values():
            probe = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True)
            require_empty.append(probe.returncode != 0)
        assert all(require_empty), 'No candidate image may already exist in the fresh daemon cache.'
        passed('candidate_cache_empty_before_pull')
        # The supported driver creates secrets, roles, migrations and seed data.
        # No environment file or database pre-step is supplied by the test.
        run(sys.executable, 'deploy/bootstrap.py', 'up', '--candidate', str(candidate),
            '--project', 'coinline-adsi-oci-proof', '--env-file', str(envfile))
        config = settings(envfile)
        assert envfile.exists() and envfile.stat().st_mode & 0o077 == 0
        os.environ.update(config)
        os.environ.update(images)
        os.environ.update(COMPOSE_PROJECT_NAME='coinline-adsi-oci-proof', COMPOSE_ENV_FILES=str(envfile),
                          COMPOSE_FILE=str(ROOT / 'compose.yaml'), ADSI_ENV_FILE=str(envfile))
        passed('generated_secret_fresh_volume_digest_bootstrap')
        with httpx.Client(base_url='http://127.0.0.1:8080', timeout=8, trust_env=False,
                          headers={'X-Coinline-CSRF': 'request'}) as client:
            assert client.get('/health').status_code == 200
            assert client.post('/api/v1/session', json={'password': config['ADSI_ADMIN_PASSWORD']}).status_code == 200
        passed('ready_and_actual_console_login')
        from live_extra_services import press
        from live_sip_app import terminal
        with terminal('6501') as call:
            call.display('COINLINE INFOLINE', timeout=60)
            press(call, '2', 'WEATHER')
            press(call, '0', 'COINLINE INFOLINE')
            time.sleep(.8)
            call.press('0')
            assert call.process.wait(timeout=20) == 0
        passed('actual_sip_infoline_navigation_and_release')
        os.environ['ADSI_SHADYBANK_MODE'] = 'demo'
        run('docker', 'compose', '--profile', 'verify', 'up', '-d', '--no-deps', '--no-build', '--wait', 'app')
        run(sys.executable, 'tests/live_shadybank.py')
        passed('actual_synthetic_bank_cancel_confirm_history_and_pin_gate')
        observed = {}
        for name, variable in (('app', 'ADSI_APP_IMAGE'), ('gateway', 'ADSI_GATEWAY_IMAGE'), ('db', 'ADSI_POSTGRES_IMAGE')):
            identifier = run('docker', 'compose', 'ps', '-q', name).decode().strip()
            value = json.loads(run('docker', 'inspect', identifier))[0]
            assert value['Config']['Image'] == images[variable]
            assert value['Config']['Labels']['org.opencontainers.image.revision'] == revision
            observed[name] = {'image_reference': value['Config']['Image'], 'image_id': value['Image']}
        report['running_components'] = observed
        count = run('docker', 'compose', 'exec', '-T', 'gateway', 'asterisk', '-C', '/run/asterisk/asterisk.conf',
                    '-rx', 'core show channels count')
        assert b'0 active channels' in count
        passed('restored_identity_and_no_stranded_channels')
        report['complete'] = True
    except Exception as error:
        report['failure_category'] = type(error).__name__
        raise
    finally:
        report['limitations'] = ['Isolated candidate restoration only; no release approval or native/physical claim.',
                                 'Banking in this install rehearsal is the in-memory synthetic app, not the separately qualified external service.']
        output.write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
