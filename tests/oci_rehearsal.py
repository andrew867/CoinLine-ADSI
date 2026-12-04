"""Restore retained OCI bytes into an empty isolated daemon and run real calls.

This qualification helper retains its volumes and private logs. It does not
publish images, delete state, or mount the host Docker socket into a helper.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.oci_bundle import restore, sha

DIND = 'docker:29-dind@sha256:788c403e819858c41171119a6fa32ac79431d3ea5b50596a9712a5a7db5a1679'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--source-registry-container', required=True)
    parser.add_argument('--driver-image', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert re.fullmatch(r'coinline-adsi-[A-Za-z0-9_.-]+', args.source_registry_container)
    args.output.mkdir()
    output = args.output.resolve()
    identity = 'coinline-adsi-oci-' + uuid4().hex[:10]
    daemon, driver = identity + '-daemon', identity + '-driver'
    volumes = {key: identity + '-' + key for key in ('data', 'run', 'work')}
    report = {'candidate_only': True, 'complete': False, 'identity': identity, 'results': {},
              'started_utc': datetime.now(timezone.utc).isoformat(), 'archive_sha256': args.sha256,
              'tool_images': {'daemon': DIND}, 'volumes': volumes, 'limitations': [
                  'Protected local archive transport; hosted private artifact delivery is not tested.',
                  'No release approval, public image publication or native/physical qualification.']}
    source_stopped = False
    daemon_started = False
    driver_started = False
    cleanup = []

    def command(*argv, data=None, stdin=None, check=True, timeout=120):
        result = subprocess.run(argv, input=data, stdin=stdin, capture_output=True, cwd=ROOT, timeout=timeout)
        with (output / 'commands.log').open('ab') as log:
            log.write(('COMMAND ' + ' '.join(argv) + '\n').encode())
            log.write(result.stdout + result.stderr + b'\n')
        if check and result.returncode:
            raise subprocess.CalledProcessError(result.returncode, argv)
        return result

    def nested(*argv, **kwargs):
        return command('docker', 'exec', daemon, 'docker', *argv, **kwargs)

    def passed(name):
        report['results'][name] = 'PASS'
        (output / 'report.json').write_text(json.dumps(report, indent=2))
        print('OCI rehearsal:', name, 'passed.', flush=True)

    def stop_original():
        nonlocal source_stopped
        source_stopped = True
        command('docker', 'stop', args.source_registry_container)
        state = json.loads(command('docker', 'inspect', args.source_registry_container).stdout)[0]
        assert not state['State']['Running']
        report['source_registry_stopped_utc'] = datetime.now(timezone.utc).isoformat()
        passed('complete_bundle_validated_before_source_registry_stop_and_import')

    try:
        source = json.loads(command('docker', 'inspect', args.source_registry_container).stdout)[0]
        assert source['State']['Running'] and source['Config']['Image'].startswith(('registry:', 'registry@'))
        assert sha(args.archive) == args.sha256
        driver_image = json.loads(command('docker', 'image', 'inspect', args.driver_image).stdout)[0]['Id']
        registry = json.loads(command('docker', 'image', 'inspect', 'registry:2').stdout)[0]
        report['tool_images'].update(driver=driver_image, registry_id=registry['Id'], registry_refs=registry.get('RepoDigests', []))
        for name in volumes.values():
            assert command('docker', 'volume', 'inspect', name, check=False).returncode != 0
            command('docker', 'volume', 'create', '--label', 'coinline.adsi.scope=qualification', name)
        command('docker', 'run', '-d', '--name', daemon, '--privileged', '--network', 'none', '--memory', '2g', '--cpus', '2',
                '-e', 'DOCKER_TLS_CERTDIR=', '--mount', f'type=volume,src={volumes["data"]},dst=/var/lib/docker',
                '--mount', f'type=volume,src={volumes["run"]},dst=/var/run',
                '--mount', f'type=volume,src={volumes["work"]},dst=/work,volume-nocopy',
                DIND, 'dockerd', '--host=unix:///var/run/docker.sock', '--storage-driver=overlay2')
        daemon_started = True
        until = time.monotonic() + 60
        while True:
            probe = nested('info', '--format', '{{.ServerVersion}}', check=False, timeout=8)
            if probe.returncode == 0:
                break
            assert time.monotonic() < until, 'Isolated Docker daemon failed startup.'
            time.sleep(1)
        state = json.loads(command('docker', 'inspect', daemon).stdout)[0]
        assert state['HostConfig']['NetworkMode'] == 'none'
        assert not nested('image', 'ls', '-aq').stdout.strip(), 'Independent daemon must have no image cache.'
        report['isolated_daemon'] = {'version': probe.stdout.decode().strip(), 'network': 'none',
                                     'initial_image_count': 0, 'host_socket_mounted': False, 'memory_bytes': 2 * 1024**3, 'cpus': 2}
        passed('fresh_daemon_without_candidate_cache_or_original_registry_path')
        tool_tar = output / 'registry-tool.tar'
        with tool_tar.open('xb') as target:
            subprocess.run(['docker', 'save', 'registry:2'], stdout=target, check=True)
        with tarfile.open(tool_tar) as tool:
            manifest = json.load(tool.extractfile('manifest.json'))
            assert len(manifest) == 1
            config_digest = 'sha256:' + hashlib.file_digest(tool.extractfile(manifest[0]['Config']), 'sha256').hexdigest()
        with tool_tar.open('rb') as source_file:
            command('docker', 'exec', '-i', daemon, 'docker', 'load', stdin=source_file)
        loaded = json.loads(nested('image', 'inspect', 'registry:2').stdout)[0]
        assert loaded['Id'] == config_digest
        report['tool_images']['registry_config_digest'] = config_digest
        nested('run', '-d', '--name', 'restored-registry', '-p', '127.0.0.1:25002:5000', loaded['Id'])
        # Skopeo reaches only the new loopback registry in the isolated namespace.
        restore(argparse.Namespace(archive=args.archive.resolve(), sha256=args.sha256, output=output / 'restored',
            registry='127.0.0.1:25002/restored', registry_container=daemon, endpoint_port=25002), stop_original)
        passed('retained_archive_import_preserves_all_indexes_platforms_and_attestations')
        init = (ROOT / 'tests/oci_rehearsal_init.py').read_bytes()
        initialized = command('docker', 'run', '--rm', '-i', '--network', 'none', '--workdir', '/', '--mount', f'type=volume,src={volumes["work"]},dst=/work,volume-nocopy',
                '--mount', f'type=bind,src={output / "restored"},dst=/inputs,readonly',
                '--mount', f'type=bind,src={ROOT / "tests"},dst=/tooling,readonly',
                driver_image, 'python', '-', data=init)
        preparation = json.loads(initialized.stdout)
        assert preparation['driver_sha256'] == sha(ROOT / 'tests/oci_rehearsal_inner.py')
        assert preparation['source_commit'] == json.loads((output / 'restored/candidate.json').read_text())['source_commit']
        report['source_preparation'] = preparation
        passed('exact_source_in_daemon_visible_fresh_work_volume')
        command('docker', 'run', '-d', '--name', driver, '--network', 'container:' + daemon,
                '--mount', f'type=volume,src={volumes["work"]},dst=/work,volume-nocopy',
                '--mount', f'type=volume,src={volumes["run"]},dst=/var/run', driver_image)
        driver_started = True
        status = command('docker', 'wait', driver, timeout=900).stdout.decode().strip()
        command('docker', 'cp', driver + ':/work/rehearsal-report.json', str(output / 'install-report.json'), check=False)
        command('docker', 'logs', driver, check=False)
        assert status == '0', 'Supported digest install/workflow failed in the isolated environment.'
        installed = json.loads((output / 'install-report.json').read_text())
        assert installed['complete'] is True and all(v == 'PASS' for v in installed['results'].values())
        assert not json.loads(command('docker', 'inspect', args.source_registry_container).stdout)[0]['State']['Running']
        passed('actual_fresh_volume_install_and_sip_workflows_with_original_registry_stopped')
        report['install_report_sha256'] = sha(output / 'install-report.json')
        report['restore_report_sha256'] = sha(output / 'restored/restore-report.json')
        report['complete'] = True
    except Exception as error:
        report['failure_category'] = type(error).__name__
        raise
    finally:
        for name, started in ((driver, driver_started), (daemon, daemon_started)):
            if started:
                try:
                    if name == driver:
                        command('docker', 'cp', driver + ':/work/workflow-commands.log',
                                str(output / 'workflow-commands.log'), check=False)
                    command('docker', 'logs', name, check=False)
                    command('docker', 'stop', '--time', '20', name)
                except Exception as error:
                    cleanup.append(type(error).__name__)
        if source_stopped:
            try:
                command('docker', 'start', args.source_registry_container)
                assert json.loads(command('docker', 'inspect', args.source_registry_container).stdout)[0]['State']['Running']
                report['original_registry_restored'] = True
            except Exception as error:
                cleanup.append(type(error).__name__)
        report['cleanup_errors'] = cleanup
        report['complete'] = report['complete'] and not cleanup
        report['ended_utc'] = datetime.now(timezone.utc).isoformat()
        (output / 'report.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
