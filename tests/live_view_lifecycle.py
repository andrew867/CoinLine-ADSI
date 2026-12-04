"""Verify Linux bootstrap view owns its listener through process teardown."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cycles', type=int, default=20)
    args = parser.parse_args()
    if not sys.platform.startswith('linux') or not 1 <= args.cycles <= 100:
        parser.error('This process-ownership test requires Linux and 1 through 100 cycles.')
    output = args.output.resolve()
    output.mkdir()
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    command = [sys.executable, str(ROOT / 'deploy/bootstrap.py'), 'view',
               '--project', 'coinline-adsi-view-lifecycle', '--env-file', str(output / '.env.lifecycle'),
               '--terminal-port', str(port)]
    report = {'platform': sys.platform, 'cycles': [], 'complete': False,
              'bootstrap_sha256': hashlib.sha256((ROOT / 'deploy/bootstrap.py').read_bytes()).hexdigest(),
              'scope': 'Bootstrap view process ownership and HTTP teardown; no SIP call or service startup.'}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for ordinal in range(1, args.cycles + 1):
            row = {'ordinal': ordinal, 'started_utc': datetime.now(timezone.utc).isoformat()}
            report['cycles'].append(row)
            with (output / f'process-{ordinal:02}.log').open('xb') as log:
                process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
                try:
                    end = time.monotonic() + 60
                    while True:
                        try:
                            with opener.open(f'http://127.0.0.1:{port}/', timeout=.2) as response:
                                if response.status == 200:
                                    break
                        except OSError:
                            pass
                        assert process.poll() is None and time.monotonic() < end, 'Bootstrap view did not start.'
                        time.sleep(.05)
                    argv = Path(f'/proc/{process.pid}/cmdline').read_bytes().split(b'\0')
                    assert str(ROOT / 'terminal-emu/view.py').encode() in argv, 'Foreground PID is not the listening view.'
                    assert not Path(f'/proc/{process.pid}/task/{process.pid}/children').read_text().strip(), 'Unexpected listener child.'
                    row['foreground_owns_view'] = True
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGTERM)
                        process.wait(timeout=15)
                    with socket.socket() as probe:
                        probe.settimeout(2)
                        assert probe.connect_ex(('127.0.0.1', port)) != 0, 'The handset controller still listens after teardown.'
                row.update(listener_closed=True, exit_code=process.returncode,
                           ended_utc=datetime.now(timezone.utc).isoformat())
        report['complete'] = True
    finally:
        (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f'Verified {len(report["cycles"])} Linux view launches, foreground ownership and immediate listener closure.')


if __name__ == '__main__':
    main()
