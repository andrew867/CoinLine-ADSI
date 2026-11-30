"""Diagnostic controls, not a release qualification or root-cause assertion."""

import argparse
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.alpha_manifest import sha256
from deploy.build_candidate import record, repository_digest
from deploy.init_lab import settings
from deploy.recovery import Lab
from candidate_diagnostics import collect


def module_variant(candidate_path, output):
    """Change loading only; retain the exact baseline core and shared objects."""
    candidate = json.loads(candidate_path.read_text())
    baseline = candidate['components']['gateway']
    assert baseline['repository'].startswith('127.0.0.1:')
    directory = output / 'no-device-state-assets'
    directory.mkdir()
    context = directory / 'empty-context'
    context.mkdir()
    dockerfile = directory / 'Dockerfile'
    dockerfile.write_text(f"FROM {baseline['repository']}@{baseline['digest']}\nUSER root\n"
                         "RUN sed -i '/^res_stasis_device_state$/d' /opt/coinline/modules\nUSER asterisk\n")
    tag = baseline['repository'] + '-without-device-state:' + candidate['source_commit'][:12]
    subprocess.run(['docker', 'build', '--platform', 'linux/amd64', '-f', str(dockerfile), '-t', tag, str(context)], check=True)
    subprocess.run(['docker', 'push', tag], check=True)
    result = copy.deepcopy(candidate)
    result['components']['gateway'] = record(repository_digest(tag), candidate['source_commit'], 'gateway', directory)
    assets = [candidate['source_bundle'], *(a for items in candidate['runtime_inventory'].values() for a in items),
              *(c['module_inventory'] for name, c in candidate['components'].items() if name != 'gateway' and 'module_inventory' in c)]
    for asset in assets:
        shutil.copyfile(candidate_path.parent / asset['name'], directory / asset['name'])
    def files(component):
        return subprocess.check_output(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'sh',
            component['repository'] + '@' + component['digest'], '-c',
            'sha256sum /usr/sbin/asterisk /usr/lib/asterisk/modules/*.so'])
    before, after = files(baseline), files(result['components']['gateway'])
    assert before == after, 'Only the module-loading allowlist may differ.'
    proof = {'delta': 'Do not load res_stasis_device_state', 'core_and_module_files_identical': True,
             'baseline_gateway': baseline['digest'], 'variant_gateway': result['components']['gateway']['digest'],
             'dockerfile_sha256': sha256(dockerfile)}
    path = directory / 'candidate.json'
    path.write_text(json.dumps(result, indent=2))
    return path, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--diagnostic-image', required=True)
    args = parser.parse_args()
    args.output.mkdir()
    candidate = json.loads(args.candidate.read_text())
    report = {'source_commit': candidate['source_commit'], 'candidate_sha256': sha256(args.candidate),
              'diagnostic_only': True, 'cause_established': False, 'cases': {}}
    expected_ids = None
    try:
        for label, condition in (('matched-control', 'matched-control'), ('matched-observer', 'matched-observer'),
                                 ('original', 'original'), ('module-only-fix', 'original')):
            selected = args.candidate
            if label == 'module-only-fix':
                selected, report['module_only_delta'] = module_variant(args.candidate, args.output.resolve())
            project = 'coinline-adsi-ari-' + label
            directory = (args.output / label).resolve()
            directory.mkdir()
            envfile = directory / '.env.case'
            case = report['cases'][label] = {'complete': False, 'condition': condition}
            process = subprocess.run([sys.executable, str(ROOT / 'deploy/bootstrap.py'), 'up',
                '--candidate', str(selected.resolve()), '--project', project, '--env-file', str(envfile)],
                cwd=ROOT, text=True, capture_output=True, timeout=300)
            if process.returncode:
                case['setup_exit_code'] = process.returncode
                continue
            lab = Lab(project, envfile, selected)
            lab.environment.update(settings(envfile))
            lab.environment.update(lab.images)
            lab.environment.update(COMPOSE_PROJECT_NAME=project, COMPOSE_ENV_FILES=str(envfile),
                                   ADSI_ENV_FILE=str(envfile), ADSI_ARI_DIAGNOSTIC_IMAGE=args.diagnostic_image)
            before = {name: lab.container(name) for name in ('app', 'gateway', 'db')}
            ids = {name: value['Image'] for name, value in before.items()}
            case['image_ids'] = ids
            if expected_ids is None: expected_ids = ids
            if label == 'module-only-fix':
                assert all(ids[name] == expected_ids[name] for name in ('app', 'db'))
            else:
                assert ids == expected_ids, 'Matched baseline cases must use exactly the same image bytes.'
            case['gateway_started_at'] = before['gateway']['State']['StartedAt']
            case['experiment_started_utc'] = datetime.now(timezone.utc).isoformat()
            try:
                outcome = subprocess.run([sys.executable, str(ROOT / 'tests/live_ari_restart.py'), '--project', project,
                    '--cycles', '20', '--dtmf-condition', condition, '--observer-reports', str(directory)],
                    cwd=ROOT, env=lab.environment, text=True, capture_output=True, timeout=900)
                case['command_exit_code'] = outcome.returncode
                case['completed_recreations'] = len(re.findall(r'ARI restart \d+/20:', outcome.stdout))
                after = lab.container('gateway')
                case['gateway_preserved'] = (after['Id'] == before['gateway']['Id'] and
                    after['State']['StartedAt'] == before['gateway']['State']['StartedAt'] and
                    after['RestartCount'] == before['gateway']['RestartCount'])
                case['diagnostics'] = collect(lab.compose, lab.environment, '8080')
                loaded = lab.run('exec', '-T', 'gateway', 'asterisk', '-C', '/run/asterisk/asterisk.conf',
                                 '-rx', 'module show like res_stasis_device_state.so').decode()
                case['device_state_module_loaded'] = any(line.startswith('res_stasis_device_state.so') for line in loaded.splitlines())
                case['complete'] = outcome.returncode == 0 and case['gateway_preserved'] and case['completed_recreations'] == 20
            finally:
                case['experiment_ended_utc'] = datetime.now(timezone.utc).isoformat()
                (args.output / 'report.json').write_text(json.dumps(report, indent=2))
                lab.run('stop')
    finally:
        (args.output / 'report.json').write_text(json.dumps(report, indent=2))
    if not all(case['complete'] for case in report['cases'].values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
