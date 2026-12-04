"""Fetch the exact bundled source, retaining checksum gates and bounded diagnostics."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


def metadata(path, versions, upstream_md5):
    value = json.loads(path.read_text())
    version, commit = value['version'], value['upstream_commit']
    if not re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?', version) or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Invalid upstream source identity.')
    name = f'pjproject-{version}.tar.bz2'
    url = f'https://raw.githubusercontent.com/asterisk/third-party/{commit}/pjproject/{version}/{name}'
    if value['name'] != name or value['url'] != url or not re.fullmatch(r'[0-9a-f]{64}', value['sha256']):
        raise ValueError('Unexpected source publisher, name or digest.')
    if type(value['bytes']) is not int or not 0 < value['bytes'] <= 64 * 1024 * 1024:
        raise ValueError('Invalid source archive length.')
    if not re.search(r'^PJPROJECT_VERSION=' + re.escape(version) + r'$', versions.read_text(), re.M):
        raise ValueError('Pinned dependency version differs from Asterisk.')
    required = [line.split() for line in upstream_md5.read_text().splitlines() if line.strip()]
    if required != [[value['md5'], name]] or not re.fullmatch(r'[0-9a-f]{32}', value['md5']):
        raise ValueError('Pinned digest differs from the original Asterisk checksum.')
    return value


def hashes(path):
    result = {'bytes': path.stat().st_size}
    for algorithm in ('sha256', 'md5'):
        with path.open('rb') as source:
            result[algorithm] = hashlib.file_digest(source, algorithm).hexdigest()
    return result


def fetch(value, destination):
    if destination.exists() or destination.name != value['name']:
        raise ValueError('Source destination must be new and match the pinned archive name.')
    for attempt in range(1, 4):
        descriptor, temporary = tempfile.mkstemp(prefix=value['name'] + f'.attempt-{attempt}-', dir=destination.parent)
        os.close(descriptor)
        temporary = Path(temporary)
        command = ['curl', '--silent', '--show-error', '--fail', '--location', '--connect-timeout', '5',
                   '--max-time', '60', '--max-filesize', str(64 * 1024 * 1024),
                   '--output', str(temporary), '--write-out', '%{json}', value['url']]
        record = {'attempt': attempt, 'upstream_commit': value['upstream_commit']}
        try:
            response = subprocess.run(command, capture_output=True, timeout=70)
            info = json.loads(response.stdout)
            record.update(return_code=response.returncode, http_status=info.get('http_code'), content_type=info.get('content_type'))
        except (subprocess.TimeoutExpired, ValueError, OSError) as error:
            record.update(return_code=None, http_status=None, content_type=None, error_category=type(error).__name__)
        observed = hashes(temporary)
        record.update(observed)
        record['verified'] = (record['return_code'] == 0 and record['http_status'] == 200 and
                              all(observed[key] == value[key] for key in ('bytes', 'sha256', 'md5')))
        print(json.dumps(record), flush=True)
        if record['verified']:
            temporary.rename(destination)
            return
        # Failed bodies stay in the disposable build filesystem. Diagnostics
        # retain only type/status/length/digests, never response content.
        if attempt < 3:
            time.sleep(1)
    raise ValueError('Pinned source retrieval failed; expected identities remain unchanged.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--versions', type=Path, required=True)
    parser.add_argument('--upstream-md5', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    fetch(metadata(args.metadata, args.versions, args.upstream_md5), args.destination)


if __name__ == '__main__':
    main()
