"""Prepare a new daemon-visible work volume from verified candidate sidecars."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile


def main():
    source, work = Path('/inputs'), Path('/work')
    assert not any(work.iterdir()), 'A new empty work volume is required.'
    candidate = json.loads((source / 'candidate.json').read_text())
    asset = candidate['source_bundle']
    archive = source / asset['name']
    with archive.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == asset['sha256']
    root = work / 'source'
    root.mkdir()
    with tarfile.open(archive) as tar:
        entries = tar.getmembers()
        assert len(entries) < 10_000 and sum(e.size for e in entries) < 128 * 1024 * 1024
        for entry in entries:
            path = PurePosixPath(entry.name)
            assert not path.is_absolute() and '..' not in path.parts and (entry.isfile() or entry.isdir())
            assert path.parts and path.parts[0] == 'coinline-adsi', 'Unexpected project archive prefix.'
            target = root.joinpath(*path.parts[1:])
            assert target.resolve().is_relative_to(root.resolve())
            if entry.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as output:
                    shutil.copyfileobj(tar.extractfile(entry), output)
                target.chmod(entry.mode & 0o777)
    assert (root / 'deploy/bootstrap.py').is_file() and (root / 'compose.yaml').is_file()
    shutil.copyfile(source / 'candidate.json', work / 'candidate.json')
    for path in source.iterdir():
        if path.is_file() and path.name not in ('candidate.json', 'restore-report.json'):
            shutil.copyfile(path, work / path.name)
    shutil.copyfile('/tooling/oci_rehearsal_inner.py', work / 'driver.py')
    with (work / 'driver.py').open('rb') as stream:
        driver_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    print(json.dumps({'source_commit': candidate['source_commit'],
                      'source_bundle_sha256': asset['sha256'], 'driver_sha256': driver_sha}))


if __name__ == '__main__':
    main()
