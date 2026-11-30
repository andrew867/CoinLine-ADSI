"""Verify retained Debian source archives against exact candidate records."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


def check_archive(path: Path, component: dict, installed_sources=None) -> dict:
    asset = next(asset for asset in component['assets'] if asset['name'] == path.name)
    with path.open('rb') as source:
        archive_hash = hashlib.file_digest(source, 'sha256').hexdigest()
    if archive_hash != asset['sha256']:
        raise ValueError('Source archive differs from the collected image record.')
    files, expected = {}, {}
    descriptors = 0
    status, inventory, descriptor_sources = [], [], set()
    with tarfile.open(path, 'r|gz') as archive:
        for entry in archive:
            name = PurePosixPath(entry.name)
            if name.is_absolute() or '..' in name.parts:
                raise ValueError('Source archive contains an unsafe path.')
            if entry.isdir():
                continue
            if not entry.isfile() or str(name) in files:
                raise ValueError('Source archive contains a link, special file or duplicate.')
            payload = archive.extractfile(entry)
            if name.suffix == '.dsc':
                if entry.size >= 1000000:
                    raise ValueError('Source descriptor exceeds the review bound.')
                data = payload.read()
                files[str(name)] = (len(data), hashlib.sha256(data).hexdigest())
                descriptors += 1
                lines = data.decode().splitlines()
                package = next(line.split(': ', 1)[1] for line in lines if line.startswith('Source: '))
                version = next(line.split(': ', 1)[1] for line in lines if line.startswith('Version: '))
                if (package, version) in descriptor_sources:
                    raise ValueError('Repeated source package descriptor.')
                descriptor_sources.add((package, version))
                start = lines.index('Checksums-Sha256:') + 1
                for line in lines[start:]:
                    if not line.startswith(' '):
                        break
                    digest, size, filename = line.split()
                    target = name.parent / filename
                    if target.is_absolute() or '..' in target.parts or str(target) in expected:
                        raise ValueError('Source descriptor contains an unsafe or repeated asset.')
                    if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                        raise ValueError('Invalid descriptor SHA-256.')
                    expected[str(target)] = (int(size), digest)
            elif str(name) in ('source-status.tsv', 'packages.tsv'):
                data = payload.read()
                if str(name) == 'source-status.tsv':
                    status = data.decode().splitlines()
                else:
                    inventory = data.decode().splitlines()
                files[str(name)] = (len(data), hashlib.sha256(data).hexdigest())
            else:
                files[str(name)] = (entry.size, hashlib.file_digest(payload, 'sha256').hexdigest())
    count = component['source_packages']
    if not count or len(status) != count or descriptors != count or not expected:
        raise ValueError('Incomplete source status or descriptor set.')
    if len(set(status)) != count or any(len(line.split('\t')) != 3 or not line.endswith('\tOK') for line in status):
        raise ValueError('Missing, duplicate or failed source package status.')
    if len(inventory) != count or any(len(line.split('\t')) != 2 for line in inventory):
        raise ValueError('Incomplete source package/version inventory.')
    packages = {tuple(line.split('\t')) for line in inventory}
    status_packages = {tuple(line.split('\t')[:2]) for line in status}
    if len(packages) != count or packages != status_packages or packages != descriptor_sources:
        raise ValueError('Source inventory, status and descriptor versions disagree.')
    if installed_sources is not None and packages != installed_sources:
        raise ValueError('Retained sources differ from the exact installed source versions.')
    if any(files.get(name) != values for name, values in expected.items()):
        raise ValueError('Descriptor asset is missing, truncated or has a different hash.')
    return {'image': component['image'], 'source_archive': path.name, 'archive_sha256': archive_hash,
            'source_packages': count, 'descriptors': descriptors, 'verified_descriptor_assets': len(expected),
            'all_descriptor_sizes_and_hashes_match': True,
            'source_status_inventory_and_descriptor_versions_match': True,
            'installed_source_versions_checked': installed_sources is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    candidate = json.loads(args.candidate.read_text())
    review = json.loads(args.review.read_text())
    candidate_hash = hashlib.sha256(args.candidate.read_bytes()).hexdigest()
    if review['candidate_sha256'] != candidate_hash or review['source_commit'] != candidate['source_commit']:
        raise ValueError('Source collection is not bound to this exact candidate.')
    if set(candidate['components']) != set(review['components']):
        raise ValueError('Source collection component set differs from the candidate.')
    result = {'source_commit': candidate['source_commit'], 'candidate_sha256': candidate_hash,
              'collection_only': True, 'distribution_approved': False, 'complete': False, 'components': {}}
    try:
        for name, selected in candidate['components'].items():
            component = review['components'][name]
            if component['image'] != selected['repository'] + '@' + selected['digest']:
                raise ValueError('Source collection image differs from the candidate.')
            presence_file = args.review.parent / f'{name}.runtime-presence.json'
            expected_hash = next(asset['sha256'] for asset in component['assets'] if asset['name'] == presence_file.name)
            if hashlib.sha256(presence_file.read_bytes()).hexdigest() != expected_hash:
                raise ValueError('Installed source inventory hash differs from collection.')
            presence = json.loads(presence_file.read_text())
            if presence['image'] != component['image'] or presence['source_commit'] != candidate['source_commit']:
                raise ValueError('Installed source inventory belongs to another image/source.')
            installed = {(package['source'], package['source_version']) for package in presence['packages']}
            path = args.review.parent / f'{name}.debian-source.tar.gz'
            result['components'][name] = check_archive(path, component, installed)
        result['complete'] = True
    finally:
        with args.output.open('x', encoding='utf-8') as output:
            json.dump(result, output, indent=2)
    print(f'Verified source archive and descriptor integrity for {len(result["components"])} exact images.')


if __name__ == '__main__':
    main()
