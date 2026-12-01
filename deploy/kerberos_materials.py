"""Export source/build records from the actual immutable Kerberos consumer image."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile

if __package__:
    from .krb5.prepare import descriptor_assets, verify
    from .native_materials import source_archive
else:
    from krb5.prepare import descriptor_assets, verify
    from native_materials import source_archive


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(root):
    directory = root / 'deploy/krb5'
    result = {path.relative_to(directory).as_posix(): path for path in directory.rglob('*')
              if path.is_file() and not path.is_symlink()
              and (path.suffix in ('.py', '.sh', '.json', '.patch') or path.name == 'Dockerfile')}
    result['PROJECT-LICENSE'] = root / 'LICENSE'
    return result


def unpack(stream, directory):
    seen, total = set(), 0
    with tarfile.open(fileobj=stream, mode='r:') as archive:
        for entry in archive:
            name = PurePosixPath(entry.name)
            if (name.is_absolute() or '..' in name.parts or '\\' in entry.name or ':' in entry.name or str(name) in seen
                    or not name.parts or name.parts[0] not in ('source', 'build-info', 'build-manifest.json')):
                raise ValueError('Unsafe or repeated image build-material path.')
            seen.add(str(name))
            if len(seen) > 30:
                raise ValueError('Too many image build-material paths.')
            if entry.isdir() and name.parts[0] != 'build-manifest.json':
                continue
            total += entry.size
            if not entry.isfile() or entry.size > 20_000_000 or total > 50_000_000 or len(seen) > 30:
                raise ValueError('Unexpected type or size in image build materials.')
            target = directory / str(name)
            if not target.resolve().is_relative_to(directory.resolve()):
                raise ValueError('Image build-material path escapes the output directory.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                shutil.copyfileobj(archive.extractfile(entry), output)


def validate(directory, root):
    manifest_path = directory / 'build-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    metadata = json.loads((root / 'deploy/krb5/source.json').read_text())
    selected = inputs(root)
    if (manifest['source_version'] != metadata['version']
            or manifest['backport_version'] != metadata['backport_version']
            or manifest['patches'] != metadata['patches']
            or manifest['build_inputs'] != {name: digest(path) for name, path in selected.items()}):
        raise ValueError('Actual image build manifest differs from the selected source inputs.')
    receipt = root / 'deploy/krb5/qualified-libraries.json'
    if (manifest['component_receipt_sha256'] != digest(receipt)
            or manifest['libraries'] != json.loads(receipt.read_text())['library_sha256']):
        raise ValueError('Actual image library receipt differs.')
    descriptor = directory / 'source' / ('krb5_' + metadata['backport_version'] + '.dsc')
    if digest(descriptor) != manifest['descriptor_sha256']:
        raise ValueError('Actual image source descriptor hash differs.')
    assets = descriptor_assets(descriptor, metadata['backport_version'])
    if assets != manifest['descriptor_assets']:
        raise ValueError('Actual source descriptor and image manifest disagree.')
    expected = {path.name for path in (directory / 'source').iterdir()}
    if expected != set(assets) | {descriptor.name}:
        raise ValueError('Unexpected or missing image source material.')
    for name, asset in assets.items():
        verify(directory / 'source' / name, asset)
    for asset in metadata['assets']:
        if '.orig.' in asset['name']:
            verify(directory / 'source' / asset['name'], asset)
    build = manifest['build_info']
    if Path(build['name']).name != build['name'] or not build['name'].endswith('.buildinfo'):
        raise ValueError('Unsafe build-information name.')
    information = directory / 'build-info' / build['name']
    if set((directory / 'build-info').iterdir()) != {information} or digest(information) != build['sha256']:
        raise ValueError('Actual image build-information hash differs.')
    text = information.read_text()
    if not re.search(r'^Source: krb5$', text, re.M) or not re.search(
            r'^Version: ' + re.escape(metadata['backport_version']) + '$', text, re.M):
        raise ValueError('Actual build information has a different source identity.')
    copied = directory / 'build-input'
    copied.mkdir()
    for name, path in selected.items():
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        if digest(target) != manifest['build_inputs'][name]:
            raise ValueError('Copied source input differs from the actual image manifest.')
    return manifest


def collect(image, root, output, name):
    if not re.fullmatch(r'[a-z0-9][a-z0-9./:_-]+@sha256:[0-9a-f]{64}', image):
        raise ValueError('Build-material export requires an immutable image.')
    directory = output / (name + '-kerberos-materials')
    directory.mkdir()
    command = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none', '--read-only',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--entrypoint', 'tar', image,
               '-c', '-C', '/usr/share/coinline-krb5', 'source', 'build-info',
               '-C', '/usr/share/doc/coinline-krb5', 'build-manifest.json']
    with tempfile.TemporaryFile() as stream:
        subprocess.run(command, stdout=stream, stderr=subprocess.PIPE, check=True, timeout=60)
        if stream.tell() > 50_000_000:
            raise ValueError('Image build materials exceed the extraction bound.')
        stream.seek(0)
        unpack(stream, directory)
    manifest = validate(directory, root)
    archive = output / (name + '.kerberos-build-source.tar.gz')
    exported = source_archive({'krb5': directory / 'source', 'build-info': directory / 'build-info',
                               'build-input': directory / 'build-input',
                               'build-manifest.json': directory / 'build-manifest.json'}, archive)
    if exported['excluded_compiled_files']:
        raise ValueError('Required image source material unexpectedly contained generated code.')
    report = {'image': image, 'complete': True, 'distribution_approved': False,
              'manifest_sha256': digest(directory / 'build-manifest.json'),
              'actual_image_build_information': manifest['build_info'],
              'source_descriptor_sha256': manifest['descriptor_sha256'],
              'source_descriptor_assets': manifest['descriptor_assets'],
              'build_input_sha256': manifest['build_inputs'], 'archive': archive.name,
              'archive_sha256': exported['archive_sha256'],
              'rebuild_substitution_used': False}
    path = output / (name + '.kerberos-materials.json')
    path.write_text(json.dumps(report, indent=2) + '\n')
    return [archive, Path(str(archive) + '.manifest.json'), path]
