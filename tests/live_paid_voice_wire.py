"""Independently observe one real call to an already-qualified voice fixture."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests/paid_voice'))
from wire import review
from capture_storage import start, finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--name', required=True, help='Unique retained Docker capture/probe name prefix.')
    args = parser.parse_args()
    receipt = json.loads((args.qualification / 'handoff.json').read_text())
    report = json.loads((args.qualification / 'report.json').read_text())
    assert report['complete'], 'The real standalone suite must pass first.'
    output = args.output.resolve()
    output.mkdir(mode=0o700)
    image = report['base_components']['app']
    image = image['repository'] + '@' + image['digest']

    def run(arguments, timeout=30):
        return subprocess.run(['docker', *arguments], capture_output=True, check=True, timeout=timeout)

    name = args.name + '-capture'
    try:
        start(run, name, report['containers']['gateway']['id'], image, ROOT / 'tests/paid_voice/capture.py', output)
    except Exception as error:
        diagnostic = {'complete': False, 'phase': 'capture_startup', 'failure_category': type(error).__name__}
        if (output / 'capture-startup.json').is_file():
            diagnostic['capture'] = json.loads((output / 'capture-startup.json').read_text())
        (output / 'public-report.json').write_text(json.dumps(diagnostic, indent=2), encoding='utf-8')
        raise
    result = run(['run', '--name', args.name + '-probe', '--network', receipt['network'],
                  '--env-file', str(args.qualification.resolve() / '.env.probe-1'), report['probe_image_id'],
                  receipt['sip_host'], receipt['sip_extension'], 'caller'])
    (output / 'probe.stdout').write_bytes(result.stdout)
    (output / 'probe.stderr').write_bytes(result.stderr)
    finish(run, name, output)
    observed = review(output / 'voice.pcap', receipt['sip_host'])
    observed['qualification_sha256'] = hashlib.sha256((args.qualification / 'report.json').read_bytes()).hexdigest()
    observed['observer_sha256'] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (
        Path(__file__), ROOT / 'tests/paid_voice/capture.py', ROOT / 'tests/paid_voice/wire.py',
        ROOT / 'tests/paid_voice/capture_storage.py')}
    (output / 'report.json').write_text(json.dumps(observed, indent=2), encoding='utf-8')
    summary = {key: observed[key] for key in ('complete', 'capture_sha256', 'rtp', 'rtcp_packets',
                                             'qualification_sha256', 'observer_sha256')}
    summary['observed_signaling'] = observed['observed_signaling']
    summary['private_report_sha256'] = hashlib.sha256((output / 'report.json').read_bytes()).hexdigest()
    (output / 'public-report.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({'complete': observed['complete'], 'rtp': observed['rtp'],
                      'report_sha256': hashlib.sha256((output / 'report.json').read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
