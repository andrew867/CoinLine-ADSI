"""Copy already approved retained OCI bytes to the approved GHCR namespace."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
from uuid import uuid4

if __package__:
    from .alpha_manifest import sha256
    from .approval_inputs import check_authorization
    from .init_lab import ROOT
    from .oci_bundle import SKOPEO, require, unpack
    from .validate_release import validate
else:
    from alpha_manifest import sha256
    from approval_inputs import check_authorization
    from init_lab import ROOT
    from oci_bundle import SKOPEO, require, unpack
    from validate_release import validate


def bind_candidate(candidate, approved):
    require(candidate['source_commit'] == approved['source_commit'] and
            set(candidate['components']) == set(approved['components']) and
            candidate['source_bundle']['sha256'] == approved['compose']['source_bundle']['sha256'],
            'Retained candidate source or component set differs from approval.')
    for name, component in candidate['components'].items():
        selected = approved['components'][name]
        require(component['digest'] == selected['digest'] and component['platforms'] == selected['platforms'] and
                component['revision'] == selected['revision'], 'Retained image identity differs from approval.')


def publication_targets(approved, namespace):
    for name, component in approved['components'].items():
        require(component['repository'] == namespace + '/' + name.replace('_', '-'),
                'Staging requires project-owned destinations; upstream images cannot be pushed by this command.')


def copy_arguments(layouts, output, authfile, name, repository, commit, helper, uid, gid):
    return ['docker', 'run', '--name', helper, '--user', f'{uid}:{gid}',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--cpus', '.5', '--memory', '512m', '--memory-swap', '512m',
            '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777',
            '--tmpfs', '/var/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777',
            '-e', 'HOME=/tmp', '-e', 'XDG_CACHE_HOME=/tmp',
            '--log-driver', 'json-file', '--log-opt', 'max-size=2m', '--log-opt', 'max-file=2',
            '--mount', f'type=bind,src={layouts.resolve()},dst=/bundle,readonly',
            '--mount', f'type=bind,src={output.resolve()},dst=/reports',
            '--mount', f'type=bind,src={authfile.resolve()},dst=/run/auth.json,readonly',
            SKOPEO, 'copy', '--all', '--preserve-digests', '--dest-authfile', '/run/auth.json',
            '--digestfile', '/reports/' + name + '.digest', f'oci:/bundle/{name}:{name}',
            f'docker://{repository}:staged-{commit[:12]}']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--authfile', type=Path, required=True, help='Operator-created Skopeo auth file, outside release assets')
    parser.add_argument('--namespace', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(os.name == 'posix', 'Run approved registry staging on the qualified Linux host.')
    uid, gid = os.getuid(), os.getgid()
    require(re.fullmatch(r'ghcr\.io/[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*', args.namespace),
            'Use the approved GHCR repository namespace.')
    require(args.authfile.is_file() and not args.authfile.is_symlink() and args.authfile.stat().st_size <= 256 * 1024,
            'Use an existing bounded private registry auth file.')
    require(args.authfile.stat().st_uid == uid and stat.S_IMODE(args.authfile.stat().st_mode) & 0o077 == 0
            and os.access(args.authfile, os.R_OK), 'Registry auth must be private, readable and owned by the staging user.')
    require(not args.output.resolve().is_relative_to(args.manifest.parent.resolve()), 'Keep staging evidence outside release assets.')
    document = json.loads(args.manifest.read_text())
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    check_authorization(os.environ.get('COINLINE_RELEASE_AUTHORIZATION'), commit, sha256(args.manifest))
    approved = validate(args.manifest, ROOT, commit, document['release_tag'], args.namespace)
    publication_targets(approved, args.namespace)
    review = json.loads((args.manifest.parent / approved['supply_chain']['review_report']['name']).read_text())
    require(review.get('oci_archive_sha256') == args.sha256, 'Reviewed OCI transport identity is missing or differs.')
    args.output.mkdir(parents=True)
    report = {'complete': False, 'source_commit': commit, 'manifest_sha256': sha256(args.manifest),
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'archive_sha256': args.sha256, 'components': {}, 'cleanup': {},
              'limitations': ['Approved registry staging only; final fresh-reader install and publication remain separate.']}
    names = []
    deadline = time.monotonic() + 3300
    try:
        layouts = args.output / 'layouts'
        candidate, _ = unpack(args.archive, args.sha256, layouts)
        bind_candidate(candidate, approved)
        for name, component in approved['components'].items():
            helper = 'coinline-adsi-approved-copy-' + uuid4().hex[:10]
            names.append(helper)
            digestfile = args.output / (name + '.digest')
            subprocess.run(copy_arguments(layouts, args.output, args.authfile, name, component['repository'],
                                          commit, helper, uid, gid),
                           check=True, timeout=min(600, max(1, deadline - time.monotonic())),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            require(digestfile.read_text().strip() == component['digest'], 'Destination rewrote the approved image digest.')
            report['components'][name] = {'digest': component['digest'], 'helper': helper, 'result': 'PASS'}
        report['complete'] = True
    except Exception as error:
        report['failure_category'] = type(error).__name__
        raise
    finally:
        for name in names:
            try:
                subprocess.run(['docker', 'stop', '--time', '5', name], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=12, check=False)
                value = json.loads(subprocess.check_output(['docker', 'inspect', '--format', '{{json .State}}', name], timeout=8))
                report['cleanup'][name] = {key: value[key] for key in ('Running', 'ExitCode', 'OOMKilled', 'StartedAt', 'FinishedAt')}
                if value['Running'] or value['OOMKilled']:
                    report['complete'] = False
                if value['ExitCode']:
                    tail = subprocess.run(['docker', 'logs', '--tail', '50', name], capture_output=True, timeout=8)
                    (args.output / (name + '.log')).write_bytes((tail.stdout + tail.stderr)[-8000:])
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                report['cleanup'][name] = {'unconfirmed': type(error).__name__}
                report['complete'] = False
        report['ended_utc'] = datetime.now(timezone.utc).isoformat()
        (args.output / 'staging-report.json').write_text(json.dumps(report, indent=2) + '\n')
    require(report['complete'], 'Approved-byte staging or owned-helper cleanup did not complete.')
    print('Approved OCI indexes preserved in the approved namespace; no release tag or release published.')


if __name__ == '__main__':
    main()
