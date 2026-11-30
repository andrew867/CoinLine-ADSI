"""Retain bounded experiment evidence, excluding package/library binaries."""
import json
import shutil
from pathlib import Path
import subprocess

output = Path('build/kerberos-evidence')
output.mkdir(parents=True, exist_ok=True)
records = {}
for container in ('kerberos-fetch', 'kerberos-check'):
    state = subprocess.run(['docker', 'inspect', '--format', '{{json .State}}', container],
                           capture_output=True, text=True)
    records[container] = json.loads(state.stdout) if state.returncode == 0 else {'not_created': True}
    log = subprocess.run(['docker', 'logs', container], capture_output=True)
    (output / (container + '.log')).write_bytes(log.stdout + log.stderr)
files = ['qualification.json', 'delivery/manifest.json', 'resolver.json', 'environment-after.json', 'restore-quilt.log', 'source-package.log', 'build-dependencies.log', 'packages.log',
         'upstream-runenv.log', 'iprop-preflight.log',
         'upstream-checks.log', 'allocation-compile.log', 'security-compile.log',
         'security-baseline.log', 'security-patched.log', 'candidate/prepared.json',
         'candidate/unpack.log', 'candidate/CVE-2026-71199.patch.check.log',
         'candidate/CVE-2026-71199.patch.apply.log', 'candidate/CVE-2026-119079.patch.check.log',
         'candidate/CVE-2026-119079.patch.apply.log',
         'candidate/source/build/lib/krb5/ccache/testlog',
         'candidate/source/build/lib/krb5/ccache/testdir/krb5.conf',
         'candidate/source/build/lib/krb5/ccache/testdir/kdc.conf',
         'candidate/source/build/tests/testlog', 'candidate/source/build/tests/testdir/kdc.log',
         'candidate/source/build/tests/testdir/kadmind.log',
         'candidate/source/build/tests/testdir/krb5.conf', 'candidate/source/build/tests/testdir/kdc.conf',
         'candidate/source/build/tests/gssapi/testlog',
         'candidate/source/build/tests/gssapi/testdir/kdc.log',
         'candidate/source/build/tests/gssapi/testdir/krb5.conf',
         'candidate/source/build/tests/gssapi/testdir/kdc.conf']
for name in files:
    subprocess.run(['docker', 'cp', 'kerberos-check:/work/' + name,
                    str(output / name.replace('/', '-'))], capture_output=True)
records['source_commit'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
image = subprocess.run(['docker', 'image', 'inspect', '--format', '{{json .}}', 'kerberos-tools:experiment'],
                       capture_output=True, text=True)
if image.returncode == 0:
    value = json.loads(image.stdout)
    records['tools_image_id'] = value['Id']
records['runtime_workflows_qualified'] = False
records['binary_artifacts_retained'] = False
for path in Path('build/kerberos-network').glob('*.json'):
    shutil.copyfile(path, output / ('network-' + path.name))
(output / 'experiment.json').write_text(json.dumps(records, indent=2) + '\n')
