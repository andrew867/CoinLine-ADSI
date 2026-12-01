"""Passively retain propagation diagnostics while the original suite continues."""
import json
from pathlib import Path
import subprocess
import time

output = Path('build/kerberos-observation')
output.mkdir(parents=True)
records = {'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
           'qualification_claimed': False, 'snapshots': []}
deadline = time.monotonic() + 1200
try:
    while time.monotonic() < deadline:
        state = subprocess.check_output(['docker', 'inspect', '--format', '{{.State.Running}}', 'kerberos-check'], text=True).strip()
        if state != 'true':
            records['ended_before_observation'] = True
            break
        processes = subprocess.run(['docker', 'top', 'kerberos-check', '-eo', 'pid,ppid,uid,stat,args'],
                                   capture_output=True, text=True, timeout=15)
        if 't_iprop.py' in processes.stdout:
            for number in range(3):
                prefix = 'snapshot-' + str(number)
                processes = subprocess.run(['docker', 'top', 'kerberos-check', '-eo', 'pid,ppid,uid,stat,args'],
                                           capture_output=True, text=True, timeout=15)
                (output / (prefix + '-processes.txt')).write_text(processes.stdout + processes.stderr)
                snapshot = {'number': number, 'observed_at_unix_seconds': time.time(), 'files': {}}
                for path in ('tests/testlog', 'tests/testdir/kdc.log', 'tests/testdir/kadmind.log',
                             'tests/testdir/krb5.conf', 'tests/testdir/kdc.conf'):
                    result = subprocess.run(['docker', 'cp', 'kerberos-check:/work/candidate/source/build/' + path,
                        str(output / (prefix + '-' + path.replace('/', '-')))], capture_output=True, timeout=15)
                    snapshot['files'][path] = {'copied': result.returncode == 0}
                for name in ('iprop-preflight.log', 'upstream-checks.log'):
                    result = subprocess.run(['docker', 'cp', 'kerberos-check:/work/' + name,
                        str(output / (prefix + '-' + name))], capture_output=True, timeout=15)
                    snapshot['files'][name] = {'copied': result.returncode == 0}
                records['snapshots'].append(snapshot)
                if number < 2:
                    time.sleep(10)
            break
        time.sleep(2)
    else:
        records['observation_bound_reached'] = True
finally:
    (output / 'observation.json').write_text(json.dumps(records, indent=2) + '\n')
