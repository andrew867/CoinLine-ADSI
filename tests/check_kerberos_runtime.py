"""Bind actual app/database libraries and retained sources to their build manifests."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deploy.alpha_manifest import reference
from deploy.runtime_presence import collect

LIBRARIES = ('libkrb5.so.3', 'libk5crypto.so.3', 'libkrb5support.so.0', 'libgssapi_krb5.so.2')
PACKAGES = {'libkrb5-3', 'libk5crypto3', 'libkrb5support0', 'libgssapi-krb5-2'}


def probe(image, command):
    return subprocess.check_output(['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
        '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '0',
        '--entrypoint', command[0], image, *command[1:]], timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--project', required=True)
    args = parser.parse_args()
    candidate = json.loads(args.candidate.read_text())
    metadata = json.loads((ROOT / 'deploy/krb5/source.json').read_text())
    receipt_path = ROOT / 'deploy/krb5/qualified-libraries.json'
    receipt = json.loads(receipt_path.read_text())
    inputs = {path.relative_to(ROOT / 'deploy/krb5').as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (ROOT / 'deploy/krb5').rglob('*') if path.is_file() and not path.is_symlink()
        and (path.suffix in ('.py', '.sh', '.json', '.patch') or path.name == 'Dockerfile')}
    inputs['PROJECT-LICENSE'] = hashlib.sha256((ROOT / 'LICENSE').read_bytes()).hexdigest()
    report = {'source_commit': candidate['source_commit'],
              'candidate_sha256': hashlib.sha256(args.candidate.read_bytes()).hexdigest(),
              'complete': False, 'distribution_approved': False, 'components': {}}
    try:
        for name in ('app', 'postgres'):
            image = reference(candidate['components'][name], 'linux/amd64')
            presence = collect(image, candidate['source_commit'])
            raw = probe(image, ['cat', '/usr/share/doc/coinline-krb5/build-manifest.json'])
            manifest = json.loads(raw)
            assert manifest['source_version'] == metadata['version']
            assert manifest['backport_version'] == metadata['backport_version']
            assert manifest['patches'] == metadata['patches'] and manifest['build_inputs'] == inputs
            assert set(manifest['libraries']) == set(LIBRARIES)
            assert manifest['libraries'] == receipt['library_sha256']
            assert manifest['component_receipt_sha256'] == hashlib.sha256(receipt_path.read_bytes()).hexdigest()
            assert set(manifest['packages']) == PACKAGES
            required_assets = {asset['name'] for asset in metadata['assets'] if '.orig.' in asset['name']}
            required_assets.add('krb5_' + metadata['backport_version'] + '.debian.tar.xz')
            assert set(manifest['descriptor_assets']) == required_assets
            assert Path(manifest['build_info']['name']).name == manifest['build_info']['name']
            for package in manifest['packages']:
                actual = [item for item in presence['packages'] if item['package'].split(':')[0] == package]
                assert len(actual) == 1 and actual[0]['source'] == 'krb5'
                assert actual[0]['version'] == actual[0]['source_version'] == metadata['backport_version']
            descriptor = 'krb5_' + metadata['backport_version'] + '.dsc'
            paths = {**{'/usr/lib/x86_64-linux-gnu/' + library: digest for library, digest in manifest['libraries'].items()},
                **{'/usr/share/coinline-krb5/source/' + asset: data['sha256'] for asset, data in manifest['descriptor_assets'].items()},
                '/usr/share/coinline-krb5/source/' + descriptor: manifest['descriptor_sha256'],
                '/usr/share/coinline-krb5/build-info/' + manifest['build_info']['name']: manifest['build_info']['sha256']}
            observed = probe(image, ['sha256sum', *paths]).decode().splitlines()
            assert len(observed) == len(paths)
            assert all(re.fullmatch('[0-9a-f]{64}', value) for value in paths.values())
            for line in observed:
                digest, path = line.split(None, 1)
                assert paths[path.strip()] == digest
            service, user = ('app', 'coinline') if name == 'app' else ('db', 'postgres')
            containers = subprocess.check_output(['docker', 'ps', '-q', '--filter',
                'label=com.docker.compose.project=' + args.project, '--filter',
                'label=com.docker.compose.service=' + service], text=True).split()
            assert len(containers) == 1
            container = containers[0]
            actual_id = subprocess.check_output(['docker', 'inspect', '--format', '{{.Image}}', container], text=True).strip()
            assert actual_id == presence['image_store_id']
            maps = subprocess.check_output(['docker', 'exec', '--user', user, container, 'cat', '/proc/1/maps'], timeout=15)
            assert len(maps) < 2_000_000
            loaded = {}
            for library in LIBRARIES:
                path = subprocess.check_output(['docker', 'exec', '--user', user, container, 'readlink', '-f',
                    '/usr/lib/x86_64-linux-gnu/' + library], text=True, timeout=15).strip()
                assert path.startswith('/usr/lib/x86_64-linux-gnu/')
                assert any(line.split()[-1] == path for line in maps.decode().splitlines() if line.split())
                digest = subprocess.check_output(['docker', 'exec', '--user', user, container, 'sha256sum', path],
                                                 text=True, timeout=15).split()[0]
                assert digest == manifest['libraries'][library]
                loaded[library] = {'mapped_file': path, 'actual_file_sha256': digest}
            report['components'][name] = {'image': image, 'image_store_id': presence['image_store_id'],
                'manifest_sha256': hashlib.sha256(raw).hexdigest(), 'manifest': manifest,
                'actual_pid1_library_mappings': loaded, 'maps_sha256': hashlib.sha256(maps).hexdigest(),
                'actual_library_source_and_build_input_hashes_match': True}
        assert report['components']['app']['manifest']['libraries'] == report['components']['postgres']['manifest']['libraries']
        report['complete'] = True
    finally:
        with args.output.open('x') as target:
            json.dump(report, target, indent=2)
    print('Actual app/database backport bytes, package versions and source inputs match their manifests.')


if __name__ == '__main__':
    main()
