"""Retain and restore unqualified image bytes through a private OCI bundle.

Skopeo owns registry transport. This module validates the entire content graph
and archive before import; it never approves a release or pushes publicly.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile


SKOPEO = 'quay.io/containers/skopeo@sha256:0df8ebc073f05514f9fb4d8a991886549d2d449f5c98597163bd0a013d5baf0d'
MANIFESTS = {'application/vnd.oci.image.index.v1+json', 'application/vnd.oci.image.manifest.v1+json',
             'application/vnd.docker.distribution.manifest.list.v2+json', 'application/vnd.docker.distribution.manifest.v2+json'}
MAX_FILE = 1024 * 1024 * 1024
MAX_TOTAL = 8 * MAX_FILE


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def safe_name(value):
    path = PurePosixPath(value)
    require(value and path.parts and not path.is_absolute() and '..' not in path.parts
            and not any(c in value for c in '\\:<>"|?*') and not any(ord(c) < 32 for c in value)
            and str(path) == value, 'Unsafe archive path.')
    reserved = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
    require(all(part.rstrip(' .') == part and part.split('.')[0].upper() not in reserved for part in path.parts),
            'Unsafe cross-platform archive path.')
    return path


def candidate_assets(candidate):
    require(candidate.get('candidate_only') is True and candidate.get('candidate_version') == 1
            and 'release_tag' not in candidate and 'verification' not in candidate, 'Transport requires an unqualified candidate.')
    require(re.fullmatch(r'[0-9a-f]{40}', candidate.get('source_commit', '')), 'Invalid candidate source identity.')
    require(candidate.get('components'), 'Empty candidate component set.')
    for name, component in candidate['components'].items():
        require(re.fullmatch(r'[a-z][a-z0-9_-]{0,39}', name), 'Invalid component name.')
        require(re.fullmatch(r'sha256:[0-9a-f]{64}', component.get('digest', '')), 'Invalid component digest.')
    result = [candidate['source_bundle']]
    result.extend(asset for assets in candidate['runtime_inventory'].values() for asset in assets)
    result.extend(c['module_inventory'] for c in candidate['components'].values() if 'module_inventory' in c)
    by_name = {}
    for asset in result:
        name = asset['name']
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', name), 'Invalid candidate sidecar name.')
        require(re.fullmatch(r'[0-9a-f]{64}', asset['sha256']), 'Invalid candidate sidecar hash.')
        require(name not in by_name or by_name[name] == asset, 'Conflicting candidate sidecar.')
        by_name[name] = asset
    return by_name


def validate_layout(directory, component):
    require(not directory.is_symlink() and all(not p.is_symlink() for p in directory.rglob('*')), 'OCI layout contains a link.')
    require(json.loads((directory / 'oci-layout').read_text()) == {'imageLayoutVersion': '1.0.0'}, 'Unsupported OCI layout.')
    index = json.loads((directory / 'index.json').read_text())
    roots = index.get('manifests', [])
    require(index.get('schemaVersion') == 2 and len(roots) == 1 and roots[0]['digest'] == component['digest']
            and roots[0].get('mediaType') in MANIFESTS, 'OCI root digest or type changed.')
    seen, active = {}, set()

    def visit(descriptor, depth=0):
        require(depth <= 32, 'OCI descriptor nesting limit exceeded.')
        digest, size = descriptor.get('digest', ''), descriptor.get('size')
        require(re.fullmatch(r'sha256:[0-9a-f]{64}', digest) and type(size) is int and 0 <= size <= MAX_FILE,
                'Invalid OCI descriptor.')
        require(digest not in active, 'Cyclic OCI descriptor graph.')
        if digest in seen:
            require(seen[digest]['size'] == size and seen[digest]['media_type'] == descriptor.get('mediaType'),
                    'Conflicting OCI descriptor size or type.')
            return
        path = directory / 'blobs/sha256' / digest.split(':')[1]
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == size and sha(path) == digest.split(':')[1],
                'Missing, changed or truncated OCI blob.')
        seen[digest] = {'size': size, 'media_type': descriptor.get('mediaType')}
        if descriptor.get('mediaType') in MANIFESTS:
            require(size <= 2_000_000, 'OCI manifest exceeds limit.')
            active.add(digest)
            document = json.loads(path.read_bytes())
            require(document.get('schemaVersion') == 2 and document.get('mediaType', descriptor['mediaType']) == descriptor['mediaType'],
                    'Unsupported OCI manifest schema or type.')
            children = document.get('manifests', []) + document.get('layers', [])
            if 'config' in document:
                children.append(document['config'])
            if 'subject' in document:
                children.append(document['subject'])
            for child in children:
                visit(child, depth + 1)
            active.remove(digest)

    visit(roots[0])
    expected = {'oci-layout', 'index.json', *(f'blobs/sha256/{d.split(":")[1]}' for d in seen)}
    actual = set()
    for path in directory.rglob('*'):
        require(not path.is_symlink(), 'OCI layout contains a link.')
        if path.is_file():
            actual.add(path.relative_to(directory).as_posix())
    require(actual == expected, 'OCI layout has missing or orphaned files.')
    require(component.get('platforms'), 'Candidate platform inventory is absent.')
    for platform in component['platforms']:
        require(platform['digest'] in seen and seen[platform['digest']]['media_type'] in
                {'application/vnd.oci.image.manifest.v1+json', 'application/vnd.docker.distribution.manifest.v2+json'},
                'Candidate platform descriptor is absent.')
    return seen


def validate_directory(directory):
    record = json.loads((directory / 'bundle.json').read_text())
    require(record.get('bundle_version') == 1 and record.get('candidate_only') is True, 'Unsupported image bundle.')
    candidate = json.loads((directory / 'candidate.json').read_text())
    assets = candidate_assets(candidate)
    require(sha(directory / 'candidate.json') == record['candidate_sha256'], 'Candidate bytes changed.')
    expected = {'candidate.json', *assets}
    graphs = {}
    for name, component in candidate['components'].items():
        graphs[name] = validate_layout(directory / name, component)
        expected.update(f'{name}/{p.relative_to(directory / name).as_posix()}' for p in (directory / name).rglob('*') if p.is_file())
    require(set(record['files']) == expected, 'Bundle file inventory is incomplete.')
    actual = set()
    for path in directory.rglob('*'):
        require(not path.is_symlink(), 'Bundle contains a link.')
        if path.is_file():
            actual.add(path.relative_to(directory).as_posix())
    require(actual == expected | {'bundle.json'}, 'Unexpected bundle files.')
    total = 0
    for name, value in record['files'].items():
        path = directory.joinpath(*safe_name(name).parts)
        require(type(value['bytes']) is int and 0 <= value['bytes'] <= MAX_FILE and
                re.fullmatch(r'[0-9a-f]{64}', value['sha256']), 'Invalid bundle file descriptor.')
        require(path.stat().st_size == value['bytes'] and sha(path) == value['sha256'], 'Bundle file integrity failure.')
        total += value['bytes']
    require(total <= MAX_TOTAL, 'Bundle exceeds size limit.')
    for name, asset in assets.items():
        require(sha(directory / name) == asset['sha256'], 'Candidate sidecar differs.')
    return candidate, graphs


def pack(directory, archive):
    validate_directory(directory)
    with archive.open('xb') as output, tarfile.open(fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as target:
        for path in sorted(p for p in directory.rglob('*') if p.is_file()):
            info = tarfile.TarInfo(path.relative_to(directory).as_posix())
            info.size = path.stat().st_size
            info.mode = 0o644
            with path.open('rb') as source:
                target.addfile(info, source)
    return sha(archive)


def unpack(archive, expected, directory):
    require(re.fullmatch(r'[0-9a-f]{64}', expected) and sha(archive) == expected, 'Transport archive checksum differs.')
    observed, documents, total = {}, {}, 0
    with tarfile.open(archive) as source:
        for entry in source:
            name = str(safe_name(entry.name))
            require(entry.isfile() and name.casefold() not in observed and 0 <= entry.size <= MAX_FILE, 'Invalid or duplicate archive member.')
            total += entry.size
            require(total <= MAX_TOTAL and len(observed) < 10_000, 'Archive exceeds bounds.')
            stream = source.extractfile(entry)
            if name in ('bundle.json', 'candidate.json'):
                require(entry.size <= 2_000_000, 'Bundle descriptor exceeds limit.')
                data = stream.read()
                documents[name] = json.loads(data)
                digest = hashlib.sha256(data).hexdigest()
            else:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            observed[name.casefold()] = {'name': name, 'bytes': entry.size, 'sha256': digest}
    record = documents.get('bundle.json', {})
    require(record.get('bundle_version') == 1 and record.get('candidate_only') is True, 'Missing bundle descriptor.')
    actual = {v['name']: {k: v[k] for k in ('bytes', 'sha256')} for v in observed.values() if v['name'] != 'bundle.json'}
    require(actual == record.get('files'), 'Archive inventory or content differs.')
    require(observed.get('candidate.json', {}).get('sha256') == record.get('candidate_sha256'), 'Archived candidate differs.')
    candidate_assets(documents['candidate.json'])
    directory.mkdir()
    with tarfile.open(archive) as source:
        for entry in source:
            target = directory.joinpath(*safe_name(entry.name).parts)
            require(target.resolve().is_relative_to(directory.resolve()), 'Archive path escapes destination.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                shutil.copyfileobj(source.extractfile(entry), output, 1024 * 1024)
    return validate_directory(directory)


def copier(container, mount, *arguments, writable=True, reports=None):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', container), 'Invalid registry namespace container.')
    mounts = ['--mount', f'type=bind,src={mount.resolve()},dst=/bundle' + ('' if writable else ',readonly')]
    if reports:
        mounts.extend(('--mount', f'type=bind,src={reports.resolve()},dst=/reports'))
    subprocess.run(['docker', 'run', '--rm', '--user', '0', '--network', 'container:' + container,
                    *mounts, SKOPEO, *arguments], check=True, timeout=600)


def export(args):
    candidate = json.loads(args.candidate.read_text())
    assets = candidate_assets(candidate)
    args.output.mkdir(parents=True)
    shutil.copyfile(args.candidate, args.output / 'candidate.json')
    for name, asset in assets.items():
        source = args.candidate.parent / name
        require(sha(source) == asset['sha256'], 'Source candidate sidecar changed.')
        shutil.copyfile(source, args.output / name)
    for name, component in candidate['components'].items():
        require(re.fullmatch(r'127\.0\.0\.1:[0-9]+/[a-z0-9][a-z0-9/_.-]*', component['repository']), 'Only private loopback candidates may be exported.')
        repository = component['repository'].split('/', 1)[1]
        copier(args.registry_container, args.output, 'copy', '--all', '--preserve-digests', '--src-tls-verify=false',
               f'docker://127.0.0.1:{args.endpoint_port}/{repository}@{component["digest"]}', f'oci:/bundle/{name}:{name}')
        validate_layout(args.output / name, component)
    files = {p.relative_to(args.output).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p)}
             for p in args.output.rglob('*') if p.is_file()}
    (args.output / 'bundle.json').write_text(json.dumps({'bundle_version': 1, 'candidate_only': True,
        'candidate_sha256': sha(args.candidate), 'copier_image': SKOPEO, 'files': files}, indent=2))
    checksum = pack(args.output, args.archive)
    print(json.dumps({'candidate_only': True, 'archive_sha256': checksum, 'components': len(candidate['components'])}))


def restore(args, before_import=None):
    require(re.fullmatch(r'127\.0\.0\.1:[0-9]+/[a-z0-9][a-z0-9/_-]*', args.registry), 'Restore requires a private loopback registry namespace.')
    args.output.mkdir(parents=True)
    layouts = args.output / 'layouts'
    candidate, graphs = unpack(args.archive, args.sha256, layouts)
    restored = copy.deepcopy(candidate)
    namespace = args.registry.split('/', 1)[1]
    # Complete validation above precedes every registry mutation.
    if before_import is not None:
        before_import()
    for name, component in candidate['components'].items():
        copier(args.registry_container, layouts, 'copy', '--all', '--preserve-digests', '--dest-tls-verify=false',
               '--digestfile', f'/reports/{name}.digest', f'oci:/bundle/{name}:{name}',
               f'docker://127.0.0.1:{args.endpoint_port}/{namespace}/{name}:{candidate["source_commit"][:12]}',
               writable=False, reports=args.output)
        require((args.output / f'{name}.digest').read_text().strip() == component['digest'], 'Registry rewrote an image digest.')
        restored['components'][name]['repository'] = args.registry + '/' + name
    for name in candidate_assets(candidate):
        shutil.copyfile(layouts / name, args.output / name)
    (args.output / 'candidate.json').write_text(json.dumps(restored, indent=2))
    (args.output / 'restore-report.json').write_text(json.dumps({'candidate_only': True, 'complete': True,
        'source_commit': candidate['source_commit'], 'archive_sha256': args.sha256,
        'original_candidate_sha256': sha(layouts / 'candidate.json'),
        'restored_candidate_sha256': sha(args.output / 'candidate.json'),
        'components': {name: {'digest': c['digest'], 'verified_blobs': len(graphs[name])} for name, c in restored['components'].items()},
        'limitations': ['Restoration only; supported install/workflow qualification is separate.']}, indent=2))
    print('Candidate bytes restored with unchanged image digests; install qualification remains separate.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('export', 'restore'):
        p = sub.add_parser(action)
        p.add_argument('--registry-container', required=True)
        p.add_argument('--endpoint-port', type=int, default=5000)
        p.add_argument('--output', type=Path, required=True)
        p.add_argument('--archive', type=Path, required=True)
        if action == 'export':
            p.add_argument('--candidate', type=Path, required=True)
        else:
            p.add_argument('--sha256', required=True)
            p.add_argument('--registry', required=True)
    args = parser.parse_args()
    require(1 <= args.endpoint_port <= 65535, 'Invalid registry endpoint port.')
    (export if args.action == 'export' else restore)(args)


if __name__ == '__main__':
    main()
