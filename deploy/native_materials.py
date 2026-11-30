"""Retain native notices and export source without generated executables."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tarfile


NOTICE_PREFIXES = ('license', 'copying', 'copyright', 'notice', 'authors', 'readme')


def roots(values):
    result = {}
    for value in values:
        name, location = value.split('=', 1)
        logical = PurePosixPath(name)
        path = Path(location).resolve(strict=True)
        if logical.is_absolute() or '..' in logical.parts or name in result:
            raise ValueError('Use unique relative source-root names.')
        result[name] = path
    return result


def walk(selected):
    for name, root in selected.items():
        if root.is_file():
            yield root, PurePosixPath(name), root.parent
            continue
        def failure(error):
            raise error
        for parent, directories, files in os.walk(root, followlinks=False, onerror=failure):
            for filename in sorted(files + [entry for entry in directories if (Path(parent) / entry).is_symlink()]):
                path = Path(parent) / filename
                logical = PurePosixPath(name) / path.relative_to(root).as_posix()
                yield path, logical, root


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def notices(selected, output):
    output.mkdir(parents=True)
    records = []
    for path, logical, root in walk(selected):
        if not path.name.lower().startswith(NOTICE_PREFIXES):
            continue
        if path.is_symlink() and not path.resolve(strict=True).is_relative_to(root):
            raise ValueError('Native notice link escapes its selected root.')
        if not path.is_file():
            raise ValueError('Selected native notice is not a regular file.')
        target = output / str(logical)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        records.append({'name': str(logical), 'sha256': digest(target)})
    if not records:
        raise ValueError('No native notice material was retained.')
    report = {'complete': True, 'files': records, 'license_interpretation_approved': False}
    (output / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def compiled_suffix(path):
    return path.suffix.lower() in ('.o', '.a', '.so', '.dll', '.dylib', '.pyc') or '.so.' in path.name


def compiled(path):
    if compiled_suffix(path):
        return True
    if not path.is_file():
        return False
    with path.open('rb') as source:
        signature = source.read(8)
    return (signature.startswith((b'\x7fELF', b'MZ', b'\x00asm')) or signature == b'!<arch>\n'
            or signature[:4] in (b'\xfe\xed\xfa\xce', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xcf', b'\xcf\xfa\xed\xfe'))


def source_archive(selected, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    if any(output.resolve().is_relative_to(root) for root in selected.values() if root.is_dir()):
        raise ValueError('The source archive must be outside its selected roots.')
    kept, excluded = 0, []
    with tarfile.open(output, 'x:gz') as archive:
        for path, logical, root in walk(selected):
            target = path
            if path.is_symlink() and not compiled_suffix(path):
                target = path.resolve(strict=True)
                if not target.is_relative_to(root):
                    raise ValueError('Source link escapes its selected root.')
            if compiled(target):
                excluded.append(str(logical))
                continue
            archive.add(path, arcname=str(logical), recursive=False)
            kept += 1
    if not kept:
        raise ValueError('No source/build material was retained.')
    report = {'complete': True, 'archive_sha256': digest(output), 'retained_entries': kept,
              'excluded_compiled_files': excluded, 'distribution_approved': False}
    with Path(str(output) + '.manifest.json').open('x', encoding='utf-8') as target:
        json.dump(report, target, indent=2)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('notices', 'source'))
    parser.add_argument('--root', action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    selected = roots(args.root)
    report = notices(selected, args.output) if args.action == 'notices' else source_archive(selected, args.output)
    print(json.dumps({'complete': report['complete'], 'action': args.action,
                      'retained': len(report['files']) if args.action == 'notices' else report['retained_entries']}))


if __name__ == '__main__':
    main()
