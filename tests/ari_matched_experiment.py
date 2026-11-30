"""Diagnostic controls, not a release qualification or root-cause assertion."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.alpha_manifest import sha256
from deploy.init_lab import settings
from deploy.recovery import Lab
from candidate_diagnostics import collect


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
        for condition in ('matched-control', 'matched-observer', 'original'):
            project = 'coinline-adsi-ari-' + condition
            directory = (args.output / condition).resolve()
            directory.mkdir()
            envfile = directory / '.env.case'
            case = report['cases'][condition] = {'complete': False, 'condition': condition}
            process = subprocess.run([sys.executable, str(ROOT / 'deploy/bootstrap.py'), 'up',
                '--candidate', str(args.candidate.resolve()), '--project', project, '--env-file', str(envfile)],
                cwd=ROOT, text=True, capture_output=True, timeout=300)
            if process.returncode:
                case['setup_exit_code'] = process.returncode
                continue
            lab = Lab(project, envfile, args.candidate)
            lab.environment.update(settings(envfile))
            lab.environment.update(lab.images)
            lab.environment.update(COMPOSE_PROJECT_NAME=project, COMPOSE_ENV_FILES=str(envfile),
                                   ADSI_ENV_FILE=str(envfile), ADSI_ARI_DIAGNOSTIC_IMAGE=args.diagnostic_image)
            before = {name: lab.container(name) for name in ('app', 'gateway', 'db')}
            ids = {name: value['Image'] for name, value in before.items()}
            case['image_ids'] = ids
            if expected_ids is None: expected_ids = ids
            assert ids == expected_ids, 'Matched cases must use exactly the same image bytes.'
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
                case['complete'] = outcome.returncode == 0 and case['gateway_preserved'] and case['completed_recreations'] == 20
            finally:
                case['experiment_ended_utc'] = datetime.now(timezone.utc).isoformat()
                lab.run('stop')
    finally:
        (args.output / 'report.json').write_text(json.dumps(report, indent=2))
    if not all(case['complete'] for case in report['cases'].values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
