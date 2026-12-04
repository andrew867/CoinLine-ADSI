"""Collect exact-image package/file evidence without assigning vulnerability exceptions."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

if __package__:
    from .alpha_manifest import reference
    from .oci_bundle import candidate_assets
else:
    from alpha_manifest import reference
    from oci_bundle import candidate_assets


PROBE = r'''
set -eu
export LC_ALL=C
printf '[packages]\n'
dpkg-query -W -f='${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${db:Status-Status}\n'
printf '[files]\n'
files=$(find /usr/lib /lib /usr/local/lib /usr/bin /usr/sbin /usr/share -type f \( \
    -name '*minizip*' -o -name 'systemd-homed' -o -name 'systemd-homework' \
    -o -name 'krb5kdc' -o -name 'kadmind' -o -name 'libgssrpc*' \
    -o -name 'libkadm5*' -o -name 'libkdb5*' -o -name '*libxml2mod*' \
    -o -name 'package_index*' -o -name 'setfacl' -o -name 'infocmp' \
    -o -name 'tiffcrop' -o -name 'tiffcp' -o -name 'libtiff*' \
    -o -path '*/Archive/Tar.pm' -o -path '*/Archive/Tar/Constant.pm' \) -print)
if [ -n "$files" ]; then printf '%s\n' "$files" | sort -u; fi
printf '[end]\n'
'''


def parse(payload):
    if len(payload) > 2_000_000:
        raise ValueError('Runtime presence evidence exceeds bounds.')
    lines = payload.decode('utf-8', errors='strict').splitlines()
    if not lines or lines[0] != '[packages]' or lines[-1] != '[end]' or lines.count('[files]') != 1:
        raise ValueError('Incomplete runtime presence evidence.')
    split = lines.index('[files]')
    packages = []
    for line in lines[1:split]:
        row = line.split('\t')
        if len(row) != 5 or not re.fullmatch(r'[a-z0-9][a-z0-9+.:_-]*', row[0]):
            raise ValueError('Invalid runtime package evidence.')
        if row[4] == 'installed':
            if not all(row[:4]):
                raise ValueError('Runtime package version is missing.')
            packages.append(dict(zip(('package', 'version', 'source', 'source_version'), row[:4])))
    if not packages:
        raise ValueError('Runtime package evidence is empty.')
    files = lines[split + 1:-1]
    if any(not p.startswith(('/usr/', '/lib/')) or '..' in p.split('/') for p in files):
        raise ValueError('Invalid runtime file evidence.')
    return {'packages': packages, 'matching_files': sorted(set(files))}


def collect(image, revision):
    if not re.fullmatch(r'[a-z0-9][a-z0-9./:_-]+@sha256:[0-9a-f]{64}', image):
        raise ValueError('Runtime evidence requires an immutable image reference.')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Runtime evidence requires an exact source revision.')
    inspected = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, check=True, timeout=15)
    identity = json.loads(inspected.stdout)[0]
    if identity['Config'].get('Labels', {}).get('org.opencontainers.image.revision') != revision:
        raise ValueError('Runtime image source revision differs from the candidate.')
    if (identity['Os'], identity['Architecture']) != ('linux', 'amd64'):
        raise ValueError('Runtime presence collection is qualified only for Linux amd64.')
    command = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none', '--read-only',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '0',
               '--entrypoint', '/bin/sh', image, '-c', PROBE]
    result = subprocess.run(command, capture_output=True, check=True, timeout=60)
    return {'image': image, 'source_commit': revision, 'image_store_id': identity['Id'],
            'collection_only': True, 'distribution_approved': False,
            'probe_sha256': hashlib.sha256(PROBE.encode()).hexdigest(),
            'raw_output_sha256': hashlib.sha256(result.stdout).hexdigest(),
            'isolation': {'network': 'none', 'read_only': True, 'capabilities': [],
                          'host_mounts': [], 'pull': 'never'},
            **parse(result.stdout),
            'limitations': ['File/package observations only; no automatic CVE disposition.',
                            'Absent executables do not establish absence of affected library APIs.',
                            'Image contents do not establish the active service configuration or code reachability.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    candidate = json.loads(args.candidate.read_text())
    candidate_assets(candidate)
    report = {'source_commit': candidate['source_commit'],
              'candidate_sha256': hashlib.sha256(args.candidate.read_bytes()).hexdigest(), 'collection_only': True,
              'distribution_approved': False, 'components': {}}
    for name, component in candidate['components'].items():
        report['components'][name] = collect(reference(component, 'linux/amd64'), candidate['source_commit'])
    with args.output.open('x', encoding='utf-8') as target:
        json.dump(report, target, indent=2)
    print('Runtime presence evidence collected; vulnerability dispositions remain separate.')


if __name__ == '__main__':
    main()
