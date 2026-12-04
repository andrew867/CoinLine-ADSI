"""Keep capture output privately owned without extra Linux capabilities."""

import json
import re
import time


def start(run, name, namespace, image, script, output):
    volume = name + '-evidence'
    run(['volume', 'create', volume])
    run(['run', '-d', '--name', name, '--network', 'container:' + namespace,
         '--cap-drop', 'ALL', '--cap-add', 'NET_RAW', '--read-only', '--user', '0', '--entrypoint', 'python',
         '-v', str(script) + ':/capture.py:ro',
         '--mount', 'type=volume,source=' + volume + ',target=/evidence,volume-nocopy',
         image, '/capture.py', '/evidence/voice.pcap', '--seconds', '15'])
    end = time.monotonic() + 10
    while True:
        logs = run(['logs', name])
        state = json.loads(run(['inspect', name, '--format', '{{json .State}}']).stdout)
        failure = next((line.split(':', 1)[0] for line in reversed(logs.stderr.decode().splitlines())
                        if re.match(r'^[A-Za-z][A-Za-z0-9]*(?:Error|Exception):', line)), None)
        observed = {'ready': b'capture-ready' in logs.stdout, 'status': state['Status'],
                    'exit_code': state['ExitCode'], 'failure_class': failure}
        (output / 'capture.stdout').write_bytes(logs.stdout)
        (output / 'capture.stderr').write_bytes(logs.stderr)
        (output / 'capture-startup.json').write_text(json.dumps(observed, indent=2), encoding='utf-8')
        if observed['ready']:
            return observed
        if not state['Running']:
            raise RuntimeError(f'Passive capture exited before readiness ({failure or state["ExitCode"]}).')
        assert time.monotonic() < end, 'Passive capture failed to start.'
        time.sleep(.1)


def finish(run, name, output):
    assert run(['wait', name]).stdout.strip() == b'0'
    run(['cp', name + ':/evidence/voice.pcap', str(output / 'voice.pcap')])
    (output / 'voice.pcap').chmod(0o600)
