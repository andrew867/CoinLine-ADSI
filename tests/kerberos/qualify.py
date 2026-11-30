"""Build an isolated backport, then compare actual baseline and candidate libraries."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, '/build-input')
from prepare import prepare

ROOT = Path('/work')
METADATA = json.loads(Path('/build-input/source.json').read_text())


def run(command, name, cwd=ROOT, env=None):
    with (ROOT / (name + '.log')).open('x') as log:
        subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)


def output(command):
    return subprocess.check_output(command, text=True).strip()


def abi(path):
    symbols = output(['nm', '-D', '--defined-only', '--format=posix', str(path)])
    dynamic = output(['readelf', '-d', str(path)])
    return {'file_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'soname': next(line.split('[', 1)[1].split(']', 1)[0] for line in dynamic.splitlines() if '(SONAME)' in line),
            'needed': sorted(line.split('[', 1)[1].split(']', 1)[0] for line in dynamic.splitlines() if '(NEEDED)' in line),
            'symbols': sorted(' '.join(line.split()[:2]) for line in symbols.splitlines())}


def main():
    installed = output(['dpkg-query', '-W', '-f=${source:Version}', 'libkrb5-3'])
    if installed != METADATA['version']:
        raise ValueError('Installed comparison library differs from the recorded baseline: ' + installed)
    source = prepare(METADATA, Path('/build-input/patches'), ROOT / 'candidate', Path('/inputs'))
    changelog = source / 'debian/changelog'
    epoch = datetime.fromisoformat(METADATA['packaging_epoch_utc']).astimezone(timezone.utc)
    date = epoch.strftime('%a, %d %b %Y %H:%M:%S +0000')
    entry = (f"krb5 ({METADATA['backport_version']}) bookworm; urgency=medium\n\n"
             '  * Backport the pinned publisher CAMMAC and ASN.1 sequence fixes.\n\n'
             f' -- CoinLine ADSI build <build@localhost>  {date}\n\n')
    changelog.write_text(entry + changelog.read_text())
    for asset in METADATA['assets']:
        if '.orig.' in asset['name']:
            shutil.copyfile(ROOT / 'candidate/inputs' / asset['name'], ROOT / 'candidate' / asset['name'])
    # Build the corresponding source package before any generated objects exist.
    run(['dpkg-source', '-b', str(source)], 'source-package', ROOT / 'candidate')
    run(['dpkg-checkbuilddeps', '-B'], 'build-dependencies', source)
    # -nc preserves the source and build tree; no clean target is invoked.
    run(['dpkg-buildpackage', '-B', '-us', '-uc', '-nc', '-j2'], 'packages', source)
    build = source / 'build'
    run(['make', '-j2', 'check'], 'upstream-checks', build)
    run(['cc', '-shared', '-fPIC', '-o', str(ROOT / 'allocation.so'), '/checks/allocation.c'], 'allocation-compile')
    run(['cc', '-g', '-Wall', '-Wextra', '-Werror', '-I' + str(build / 'include'),
         '-I' + str(source / 'src/include'), '/checks/security.c', '-L' + str(build / 'lib'),
         '-lkrb5', '-lk5crypto', '-lkrb5support', '-lcom_err', '-ldl', '-o', str(ROOT / 'security')], 'security-compile')
    reports = {}
    for mode in ('baseline', 'patched'):
        env = {**os.environ, 'LD_PRELOAD': str(ROOT / 'allocation.so')}
        env['LD_LIBRARY_PATH'] = '/usr/lib/x86_64-linux-gnu' if mode == 'baseline' else str(build / 'lib')
        run([str(ROOT / 'security'), mode], 'security-' + mode, env=env)
        reports[mode] = json.loads((ROOT / ('security-' + mode + '.log')).read_text())
    libraries = {}
    for library in ('libkrb5.so.3', 'libk5crypto.so.3', 'libkrb5support.so.0', 'libgssapi_krb5.so.2'):
        before = abi(Path('/usr/lib/x86_64-linux-gnu') / library)
        after = abi(build / 'lib' / library)
        assert all(before[key] == after[key] for key in ('soname', 'symbols', 'needed')), library
        libraries[library] = {'baseline': before, 'patched': after, 'same_soname_and_versioned_symbols': True}
    report = {'source_version': installed, 'backport_version': METADATA['backport_version'],
              'security': reports, 'libraries': libraries,
              'package_build_passed': True, 'upstream_checks_passed': True, 'runtime_workflows_qualified': False}
    (ROOT / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'package_build_passed': True, 'security': reports,
                      'abi_libraries': len(libraries), 'runtime_workflows_qualified': False}))


if __name__ == '__main__':
    main()
