"""Verify the published source and apply only the pinned publisher fixes."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def verify(path, asset):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing regular source input: ' + asset['name'])
    if path.stat().st_size != asset['bytes'] or digest(path) != asset['sha256']:
        raise ValueError('Source input length or digest differs: ' + asset['name'])


def descriptor_assets(path, version):
    text = path.read_text(encoding='utf-8')
    if not re.search(r'^Source: krb5$', text, re.M) or not re.search(
            r'^Version: ' + re.escape(version) + '$', text, re.M):
        raise ValueError('Debian source identity differs.')
    block = text.split('Checksums-Sha256:\n', 1)[1]
    result = {}
    for line in block.splitlines():
        if not line.startswith(' '):
            break
        sha, length, name = line.split()
        if Path(name).name != name or name in result or not re.fullmatch(r'[0-9a-f]{64}', sha):
            raise ValueError('Unsafe or repeated descriptor asset.')
        result[name] = {'name': name, 'bytes': int(length), 'sha256': sha}
    if not result:
        raise ValueError('Empty Debian descriptor.')
    return result


def run(command, cwd, output):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=180)
    output.write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise ValueError('Source preparation failed: ' + command[0] + '; see ' + output.name)
    return result.stdout


def download(asset, target, log):
    if not asset['url'].startswith(('https://security.debian.org/', 'https://deb.debian.org/')):
        raise ValueError('Unexpected source publisher.')
    response = subprocess.run(
        ['curl', '--silent', '--show-error', '--fail', '--location',
         '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '5',
         '--max-time', '60', '--max-filesize', str(asset['bytes']),
         '--output', str(target), '--write-out', '%{json}', asset['url']],
        capture_output=True, text=True, timeout=70)
    info = json.loads(response.stdout)
    record = {'name': asset['name'], 'return_code': response.returncode,
              'http_status': info.get('http_code'), 'content_type': info.get('content_type'),
              'effective_url': info.get('url_effective'),
              'bytes': target.stat().st_size if target.exists() else 0,
              'sha256': digest(target) if target.exists() else None}
    log.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    if response.returncode or info.get('http_code') != 200:
        raise ValueError('Pinned source retrieval failed: ' + asset['name'])


def prepare(metadata, patches, output, supplied=None):
    # A new directory preserves failed attempts and prevents stale source reuse.
    output.mkdir()
    inputs = output / 'inputs'
    inputs.mkdir()
    assets = metadata['assets']
    names = [asset['name'] for asset in assets]
    if len(names) != len(set(names)) or any(Path(name).name != name for name in names):
        raise ValueError('Unsafe or repeated pinned input.')
    for asset in assets:
        target = inputs / asset['name']
        if supplied is not None:
            verify(supplied / asset['name'], asset)
            shutil.copyfile(supplied / asset['name'], target)
        else:
            download(asset, target, output / (asset['name'] + '.retrieval.json'))
        verify(target, asset)
    descriptor = inputs / metadata['descriptor']
    required = descriptor_assets(descriptor, metadata['version'])
    if set(required) != set(names) - {descriptor.name}:
        raise ValueError('Pinned inputs and Debian descriptor disagree.')
    for name, value in required.items():
        verify(inputs / name, value)
    source = output / 'source'
    run(['dpkg-source', '-x', str(descriptor.resolve()), str(source.resolve())],
        output, output / 'unpack.log')
    records = []
    for patch in metadata['patches']:
        original = patches / patch['name']
        if original.is_symlink() or digest(original) != patch['sha256']:
            raise ValueError('Publisher patch digest differs.')
        command = ['patch', '--fuzz=0', '--forward', '--batch', '-p1', '-i', str(original.resolve())]
        dry = run(command[:1] + ['--dry-run'] + command[1:], source, output / (patch['name'] + '.check.log'))
        destination = source / 'debian/patches' / patch['name']
        if destination.exists():
            raise ValueError('Publisher patch already exists in the source package.')
        shutil.copyfile(original, destination)
        with (source / 'debian/patches/series').open('a', encoding='utf-8') as series:
            series.write('\n' + patch['name'] + '\n')
        # Record the patch in Debian's quilt state. The strict dry run above
        # remains required before dpkg-source applies the identical bytes.
        applied = run(['dpkg-source', '--before-build', str(source.resolve())],
                      output, output / (patch['name'] + '.apply.log'))
        records.append({**patch, 'dry_run': dry, 'applied': applied})
    report = {'source_version': metadata['version'], 'descriptor_sha256': digest(descriptor),
              'assets': assets, 'patches': records, 'openpgp_verification_claimed': False}
    (output / 'prepared.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--patches', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--inputs', type=Path)
    args = parser.parse_args()
    source = prepare(json.loads(args.metadata.read_text()), args.patches, args.output, args.inputs)
    print('Prepared exact source with pinned publisher fixes: ' + str(source))


if __name__ == '__main__':
    main()
