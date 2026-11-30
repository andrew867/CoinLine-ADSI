"""Build an isolated backport, then compare actual baseline and candidate libraries."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

sys.path.insert(0, '/build-input')
from prepare import prepare

ROOT = Path('/work')
METADATA = json.loads(Path('/build-input/source.json').read_text())


def run(command, name, cwd=ROOT, env=None, timeout=900):
    with (ROOT / (name + '.log')).open('x') as log:
        subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)


def output(command):
    return subprocess.check_output(command, text=True).strip()


def abi(path):
    symbols = output(['nm', '-D', '--defined-only', '--format=posix', str(path)])
    dynamic = output(['readelf', '-d', str(path)])
    return {'file_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'soname': next(line.split('[', 1)[1].split(']', 1)[0] for line in dynamic.splitlines() if '(SONAME)' in line),
            'needed': sorted(line.split('[', 1)[1].split(']', 1)[0] for line in dynamic.splitlines() if '(NEEDED)' in line),
            'symbols': sorted(' '.join(line.split()[:2]) for line in symbols.splitlines())}


def environment():
    value = {'observed_at': datetime.now(timezone.utc).isoformat(),
             'hostname': socket.gethostname(), 'fqdn': socket.getfqdn(),
             'hosts_file': Path('/etc/hosts').read_text(), 'resources': {}, 'processes': {},
             'interfaces': socket.if_nameindex(), 'listener_wildcards': {}}
    for name in ('/proc/1/limits', '/proc/1/status', '/sys/fs/cgroup/pids.current',
                 '/sys/fs/cgroup/pids.max', '/sys/fs/cgroup/memory.events', '/sys/fs/cgroup/cpu.stat',
                 '/proc/net/route', '/etc/resolv.conf', '/proc/net/tcp', '/proc/net/tcp6'):
        try:
            value['resources'][name] = Path(name).read_text()
        except OSError as error:
            value['resources'][name] = {'error': str(error)}
    for process in Path('/proc').iterdir():
        if process.name.isdigit():
            try:
                value['processes'][process.name] = (process / 'cmdline').read_bytes().replace(b'\0', b' ').decode()
            except OSError as error:
                value['processes'][process.name] = {'error': str(error)}
    for hostname in {value['hostname'], value['fqdn'], 'localhost'}:
        try:
            value[hostname] = {'addresses': socket.getaddrinfo(hostname, None)}
        except OSError as error:
            value[hostname] = {'error': str(error)}
    for family in (socket.AF_INET6, socket.AF_INET):
        try:
            value['listener_wildcards'][str(int(family))] = {'result': socket.getaddrinfo(
                None, '61003', family, socket.SOCK_STREAM, 0, socket.AI_PASSIVE | socket.AI_ADDRCONFIG)}
        except OSError as error:
            value['listener_wildcards'][str(int(family))] = {'error': str(error)}
    return value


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
    # Packaging unapplies quilt. Restore it before any subsequent upstream build.
    run(['dpkg-source', '--before-build', str(source)], 'restore-quilt', ROOT / 'candidate')
    applied = (source / '.pc/applied-patches').read_text().splitlines()
    assert all(patch['name'] in applied for patch in METADATA['patches'])
    packages = {}
    installed_root = ROOT / 'installed'
    installed_root.mkdir()
    for package in ('libkrb5-3', 'libk5crypto3', 'libkrb5support0', 'libgssapi-krb5-2'):
        paths = list((ROOT / 'candidate').glob(package + '_*.deb'))
        assert len(paths) == 1, package
        path = paths[0]
        assert output(['dpkg-deb', '-f', str(path), 'Version']) == METADATA['backport_version']
        run(['dpkg-deb', '-x', str(path), str(installed_root)], 'extract-' + package)
        packages[package] = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                             'version': METADATA['backport_version']}
    patched_lib = installed_root / 'usr/lib/x86_64-linux-gnu'
    run(['cc', '-shared', '-fPIC', '-o', str(ROOT / 'allocation.so'), '/checks/allocation.c'], 'allocation-compile')
    run(['cc', '-g', '-Wall', '-Wextra', '-Werror', '-isystem', str(build / 'include'),
         '-isystem', str(source / 'src/include'), '/checks/security.c', '-L' + str(patched_lib),
         '-l:libkrb5.so.3', '-l:libk5crypto.so.3', '-l:libkrb5support.so.0',
         '-lcom_err', '-ldl', '-o', str(ROOT / 'security')], 'security-compile')
    reports = {}
    (ROOT / 'fixtures').mkdir()
    for mode in ('baseline', 'patched'):
        env = {**os.environ, 'LD_PRELOAD': str(ROOT / 'allocation.so')}
        env['LD_LIBRARY_PATH'] = '/usr/lib/x86_64-linux-gnu' if mode == 'baseline' else str(patched_lib)
        run([str(ROOT / 'security'), mode], 'security-' + mode, env=env)
        reports[mode] = json.loads((ROOT / ('security-' + mode + '.log')).read_text())
        expected = Path(env['LD_LIBRARY_PATH']) / 'libkrb5.so.3'
        assert Path(reports[mode]['loaded_library']).resolve() == expected.resolve()
    libraries = {}
    for library in ('libkrb5.so.3', 'libk5crypto.so.3', 'libkrb5support.so.0', 'libgssapi_krb5.so.2'):
        before = abi(Path('/usr/lib/x86_64-linux-gnu') / library)
        after = abi(patched_lib / library)
        assert all(before[key] == after[key] for key in ('soname', 'symbols', 'needed')), library
        libraries[library] = {'baseline': before, 'patched': after, 'same_soname_and_versioned_symbols': True}
    report = {'source_version': installed, 'backport_version': METADATA['backport_version'],
              'packages': packages, 'security': reports, 'libraries': libraries,
              'identical_input_fixtures': {path.name: {'bytes': path.stat().st_size,
                  'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for path in (ROOT / 'fixtures').glob('*.der')},
              'package_build_passed': True, 'upstream_checks_passed': False, 'runtime_workflows_qualified': False}
    (ROOT / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    (ROOT / 'resolver.json').write_text(json.dumps(environment(), indent=2) + '\n')
    try:
        routes = Path('/proc/net/route').read_text().splitlines()[1:]
        assert all(line.split()[1] != '00000000' for line in routes), 'Upstream fixture has an outbound default route'
        run(['make', 'runenv.py'], 'upstream-runenv', build)
        run([sys.executable, str(source / 'src/tests/t_iprop.py'), '-v'], 'iprop-preflight',
            build / 'tests', {**os.environ, 'PYTHONPATH': str(source / 'src/util'), 'PYTHONUNBUFFERED': '1'}, timeout=120)
        report['iprop_case_passed'] = True
        (ROOT / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
        run(['make', '-j2', 'check'], 'upstream-checks', build)
    finally:
        (ROOT / 'environment-after.json').write_text(json.dumps(environment(), indent=2) + '\n')
    report['upstream_checks_passed'] = True
    (ROOT / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'package_build_passed': True, 'security': reports,
                      'abi_libraries': len(libraries), 'runtime_workflows_qualified': False}))


if __name__ == '__main__':
    main()
