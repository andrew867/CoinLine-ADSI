"""Retain native dependency sources and notices identified by wheel SBOMs.

This is collection evidence, not license approval. Included build-only entries
remain identified by their upstream scope; missing inputs remain blockers.
"""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tomllib
from urllib.parse import parse_qs, urlsplit

import httpx


PROBE = '''
import importlib.metadata as md,json
results=[]
for dist in md.distributions():
    for entry in dist.files or ():
        if '/sboms/' not in str(entry) or not str(entry).endswith('.json'): continue
        path=dist.locate_file(entry)
        data=json.loads(path.read_text())
        results.append({'wheel':dist.metadata['Name'],'version':dist.version,
                        'sbom':path.name,'components':data.get('components',[])})
print(json.dumps(results))
'''


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def identifier(component):
    name, version = component.get('name', ''), component.get('version', '')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', name) or not re.fullmatch(r'[0-9][A-Za-z0-9.+_-]{0,63}', version):
        raise ValueError('Invalid native component identity.')
    return name, version


def classify(component):
    name, version = identifier(component)
    purl = component.get('purl', '')
    if purl.startswith(f'pkg:cargo/{name}@{version}'):
        if purl == f'pkg:cargo/{name}@{version}':
            return 'crate', f'https://crates.io/api/v1/crates/{name}/{version}/download'
        query = parse_qs(urlsplit(purl).query)
        local = query.get('download_url', [''])[0]
        if local.startswith('file://'):
            relative = PurePosixPath(local.removeprefix('file://').split('#', 1)[0])
            if relative.is_absolute() or '..' in relative.parts or '\\' in str(relative):
                raise ValueError('Unsafe local source reference.')
            return 'local', None
    if name == 'openssl':
        expected = f'https://github.com/openssl/openssl/releases/download/openssl-{version}/openssl-{version}.tar.gz'
        refs = [r.get('url') for r in component.get('externalReferences', []) if r.get('type') == 'distribution']
        if refs == [expected]:
            return 'openssl', expected
    raise ValueError('Unsupported native source reference.')


def expected_hash(component):
    values = {v.get('content') for v in component.get('hashes', []) if v.get('alg') == 'SHA-256'}
    if len(values) != 1 or not re.fullmatch(r'[0-9a-f]{64}', next(iter(values), '')):
        raise ValueError('Native component lacks one exact SHA-256.')
    return values.pop()


def download(client, url, path, expected):
    hosts = {'crates.io', 'static.crates.io', 'github.com', 'release-assets.githubusercontent.com', 'raw.githubusercontent.com'}
    for _ in range(5):
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.hostname not in hosts or parsed.username or parsed.password or parsed.port:
            raise ValueError('Unapproved native source host.')
        with client.stream('GET', url, follow_redirects=False) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                url = str(response.url.join(response.headers['location']))
                continue
            response.raise_for_status()
            size = 0
            with path.open('xb') as output:
                for block in response.iter_bytes():
                    size += len(block)
                    if size > 128 * 1024 * 1024:
                        raise ValueError('Native source archive exceeds limit.')
                    output.write(block)
            if digest(path) != expected:
                raise ValueError('Native source archive checksum differs.')
            return
    raise ValueError('Too many native source redirects.')


def members(archive):
    for entry in archive:
        path = PurePosixPath(entry.name)
        if path.is_absolute() or '..' in path.parts or '\\' in entry.name:
            raise ValueError('Unsafe native archive member.')
        yield entry, path


def retain_notices(source, output):
    found = []
    with tarfile.open(source) as archive:
        for entry, path in members(archive):
            if not entry.isfile() or not re.match(r'(?i)^(license|copying|notice|authors)([._-].*)?$', path.name):
                continue
            if entry.size > 2 * 1024 * 1024:
                raise ValueError('Native notice exceeds limit.')
            target = output.joinpath(*path.parts)
            if not target.resolve().is_relative_to(output.resolve()):
                raise ValueError('Native notice escapes output directory.')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(entry).read())
            found.append({'name': target.relative_to(output).as_posix(), 'sha256': digest(target)})
    return found


def local_source(source, name, version):
    documents = []
    with tarfile.open(source) as archive:
        for entry, path in members(archive):
            if entry.isfile() and path.name == 'Cargo.toml' and entry.size < 2 * 1024 * 1024:
                documents.append((path, tomllib.loads(archive.extractfile(entry).read().decode())))
    for path, document in documents:
        package = document.get('package', {})
        actual = package.get('version')
        if actual == {'workspace': True}:
            parents = [(p, d.get('workspace', {}).get('package', {}).get('version')) for p, d in documents
                       if p.parent in path.parents and isinstance(d.get('workspace', {}).get('package', {}).get('version'), str)]
            actual = max(parents, key=lambda item: len(item[0].parts), default=(None, None))[1]
        if package.get('name') == name and actual == version:
            return path.as_posix()
    raise ValueError('Local native component is absent from its exact Python source archive.')


def supplement_notices(client, source, output, name, version, locks):
    selected = locks.get(f'{name}@{version}')
    if selected is None:
        return [], None
    if digest(source) != selected['crate_sha256']:
        raise ValueError('Supplement does not match the exact crate archive.')
    with tarfile.open(source) as archive:
        root = f'{name}-{version}'
        vcs = json.load(archive.extractfile(root + '/.cargo_vcs_info.json'))
        package = tomllib.loads(archive.extractfile(root + '/Cargo.toml').read().decode())['package']
    if (vcs['git']['sha1'] != selected['vcs_commit'] or package['repository'] != selected['repository'] or
            package['name'] != name or package['version'] != version):
        raise ValueError('Supplement publisher identity differs from the crate.')
    repository = selected['repository'].removeprefix('https://github.com/')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) or not re.fullmatch(r'[0-9a-f]{40}', selected['vcs_commit']):
        raise ValueError('Invalid supplement publisher revision.')
    output.mkdir(parents=True)
    result = []
    for item in selected['files']:
        if not re.fullmatch(r'LICENSE[A-Za-z0-9_.-]*', item['name']):
            raise ValueError('Invalid supplement notice filename.')
        url = f"https://raw.githubusercontent.com/{repository}/{selected['vcs_commit']}/{item['name']}"
        target = output / item['name']
        download(client, url, target, item['sha256'])
        result.append({'name': target.name, 'sha256': item['sha256'], 'url': url})
    return result, {'repository': selected['repository'], 'vcs_commit': selected['vcs_commit']}


def collect(image, output, python_report):
    if '@sha256:' not in image:
        raise ValueError('Select an immutable application image.')
    output.mkdir()
    report = {'image': image, 'collection_only': True, 'distribution_approved': False, 'assets': [], 'missing': []}
    sboms = json.loads(subprocess.check_output(['docker', 'run', '--rm', '--network', 'none', '-i',
        '--entrypoint', 'python', image, '-'], input=PROBE.encode()))
    seen = {}
    supplements = json.loads(Path(__file__).with_name('wheel-notices.json').read_text())
    try:
        with httpx.Client(timeout=60, trust_env=False, headers={'User-Agent': 'CoinLine-ADSI-source-review/1'}) as client:
            for sbom in sboms:
                for component in sbom['components']:
                    name, version = identifier(component)
                    owner = {'wheel': sbom['wheel'], 'version': sbom['version'], 'sbom': sbom['sbom'],
                             'scope': component.get('scope', 'unspecified')}
                    kind, url = classify(component)
                    key = (name, version)
                    if key in seen:
                        record = seen[key]
                        if kind != 'local' and expected_hash(component) != record['sha256']:
                            raise ValueError('Conflicting native source checksums.')
                        record['owners'].append(owner)
                        continue
                    record = {'name': name, 'version': version, 'kind': kind, 'owners': [owner],
                              'licenses': component.get('licenses', [])}
                    seen[key] = record
                    report['assets'].append(record)
                    if kind == 'local':
                        sources = [a for a in python_report['assets'] if a.get('package') == sbom['wheel'] and a.get('version') == sbom['version']]
                        if len(sources) != 1:
                            raise ValueError('Missing exact Python source for local native component.')
                        source = output.parent / sources[0]['name']
                        if digest(source) != sources[0]['sha256']:
                            raise ValueError('Python source checksum differs.')
                        record.update(source_archive=source.name, source_sha256=sources[0]['sha256'],
                                      cargo_manifest=local_source(source, name, version))
                    else:
                        expected = expected_hash(component)
                        path = output / f'{name}-{version}.tar.gz'
                        download(client, url, path, expected)
                        record.update(source_archive=path.name, sha256=expected, url=url)
                        record['notices'] = retain_notices(path, output / 'notices' / f'{name}-{version}')
                        if not record['notices']:
                            record['notices'], publisher = supplement_notices(client, path,
                                output / 'notices' / f'{name}-{version}', name, version, supplements)
                            if publisher:
                                record['notice_supplement'] = publisher
                            if not record['notices']:
                                report['missing'].append({'name': name, 'version': version, 'reason': 'No named notice files in source archive or reviewed supplement.'})
                    print(f'Collected native source {name} {version}.', flush=True)
    except Exception as error:
        report['failure_category'] = type(error).__name__
        raise
    finally:
        (output / 'source-manifest.json').write_text(json.dumps(report, indent=2))
    return report
