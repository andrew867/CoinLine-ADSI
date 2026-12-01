"""Build the pinned project backport and retain its matching source inputs."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from prepare import descriptor_assets, prepare, verify

INPUT = Path(__file__).resolve().parent
PACKAGES = ('libkrb5-3', 'libk5crypto3', 'libkrb5support0', 'libgssapi-krb5-2')
LIBRARIES = ('libkrb5.so.3', 'libk5crypto.so.3', 'libkrb5support.so.0', 'libgssapi_krb5.so.2')


def output(command):
    return subprocess.check_output(command, text=True).strip()


def run(command, name, root, cwd):
    print(json.dumps({'phase': name, 'state': 'started'}), flush=True)
    with (root / (name + '.log')).open('x') as log:
        subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    print(json.dumps({'phase': name, 'state': 'passed'}), flush=True)


def build_packages(root, supplied=None):
    metadata = json.loads((INPUT / 'source.json').read_text())
    receipt = json.loads((INPUT / 'qualified-libraries.json').read_text())
    if output(['dpkg', '--print-architecture']) != 'amd64':
        raise ValueError('The qualified backport target is Linux amd64.')
    if receipt['source_version'] != metadata['version'] or receipt['backport_version'] != metadata['backport_version']:
        raise ValueError('Backport identity differs from the measured component receipt.')
    for package in PACKAGES:
        baseline = output(['dpkg-query', '-W', '-f=${source:Version}', package])
        if baseline != metadata['version']:
            raise ValueError('Build dependency differs from the recorded baseline: ' + package)
    source = prepare(metadata, INPUT / 'patches', root / 'candidate', supplied)
    changelog = source / 'debian/changelog'
    epoch = datetime.fromisoformat(metadata['packaging_epoch_utc']).astimezone(timezone.utc)
    entry = (f"krb5 ({metadata['backport_version']}) bookworm; urgency=medium\n\n"
             '  * Backport the pinned publisher CAMMAC and ASN.1 sequence fixes.\n\n'
             f" -- CoinLine ADSI build <build@localhost>  {epoch.strftime('%a, %d %b %Y %H:%M:%S +0000')}\n\n")
    changelog.write_text(entry + changelog.read_text())
    for asset in metadata['assets']:
        if '.orig.' in asset['name']:
            shutil.copyfile(root / 'candidate/inputs' / asset['name'], root / 'candidate' / asset['name'])
    run(['dpkg-source', '-b', str(source)], 'source-package', root, root / 'candidate')
    run(['dpkg-checkbuilddeps', '-B'], 'build-dependencies', root, source)
    # The new build tree and every failed attempt remain intact.
    run(['dpkg-buildpackage', '-B', '-us', '-uc', '-nc', '-j2'], 'packages', root, source)
    run(['dpkg-source', '--before-build', str(source)], 'restore-quilt', root, root / 'candidate')
    applied = (source / '.pc/applied-patches').read_text().splitlines()
    if not all(patch['name'] in applied for patch in metadata['patches']):
        raise ValueError('Publisher patches were not restored after packaging.')

    delivery = root / 'delivery'
    for name in ('packages', 'source', 'build-info'):
        (delivery / name).mkdir(parents=True)
    installed = root / 'installed'
    installed.mkdir()
    records = {}
    for package in PACKAGES:
        paths = list((root / 'candidate').glob(package + '_*.deb'))
        if len(paths) != 1:
            raise ValueError('Expected one built runtime package: ' + package)
        path = paths[0]
        if output(['dpkg-deb', '-f', str(path), 'Version']) != metadata['backport_version']:
            raise ValueError('Built package has a different version: ' + package)
        if output(['dpkg-deb', '-f', str(path), 'Package']) != package:
            raise ValueError('Built package identity differs.')
        run(['dpkg-deb', '-x', str(path), str(installed)], 'extract-' + package, root, root)
        shutil.copyfile(path, delivery / 'packages' / path.name)
        records[package] = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                            'version': metadata['backport_version']}
    (delivery / 'packages/SHA256SUMS').write_text(''.join(
        record['sha256'] + '  ' + record['file'] + '\n' for record in records.values()))
    descriptor = root / 'candidate' / ('krb5_' + metadata['backport_version'] + '.dsc')
    required = descriptor_assets(descriptor, metadata['backport_version'])
    for name, asset in required.items():
        path = descriptor.parent / name
        verify(path, asset)
        shutil.copyfile(path, delivery / 'source' / name)
    shutil.copyfile(descriptor, delivery / 'source' / descriptor.name)
    build_info = list((root / 'candidate').glob('*.buildinfo'))
    if len(build_info) != 1:
        raise ValueError('Expected one exact package build-information file.')
    shutil.copyfile(build_info[0], delivery / 'build-info' / build_info[0].name)
    (delivery / 'baseline-version').write_text(metadata['version'] + '\n')
    (delivery / 'backport-version').write_text(metadata['backport_version'] + '\n')
    shutil.copyfile(INPUT / 'install.sh', delivery / 'install.sh')
    libraries = {name: hashlib.sha256((installed / 'usr/lib/x86_64-linux-gnu' / name).read_bytes()).hexdigest()
                 for name in LIBRARIES}
    if libraries != receipt['library_sha256']:
        raise ValueError('Built library bytes differ from the measured component tuple; new qualification is required.')
    manifest = {'source_version': metadata['version'], 'backport_version': metadata['backport_version'],
                'patches': metadata['patches'], 'packages': records,
                'libraries': libraries,
                'component_receipt_sha256': hashlib.sha256((INPUT / 'qualified-libraries.json').read_bytes()).hexdigest(),
                'build_inputs': {str(path.relative_to(INPUT)): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in sorted(INPUT.rglob('*')) if path.is_file() and not path.is_symlink()
                    and (path.suffix in ('.py', '.sh', '.json', '.patch') or path.name in ('Dockerfile', 'PROJECT-LICENSE'))},
                'build_info': {'name': build_info[0].name,
                               'sha256': hashlib.sha256(build_info[0].read_bytes()).hexdigest()},
                'descriptor_sha256': hashlib.sha256(descriptor.read_bytes()).hexdigest(),
                'descriptor_assets': required, 'openpgp_verification_claimed': False}
    (delivery / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return source, installed / 'usr/lib/x86_64-linux-gnu', records


if __name__ == '__main__':
    build_packages(Path.cwd())
