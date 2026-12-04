"""Build and record an unqualified alpha digest set in a loopback registry.

This tool never creates Git tags, release records or public registry images.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

if __package__:
    from .alpha_manifest import COMPOSE_FILES, PROFILES, sha256
    from .init_lab import ROOT
    from .provenance import collect as collect_provenance, EvidenceRefusal
else:
    from alpha_manifest import COMPOSE_FILES, PROFILES, sha256
    from init_lab import ROOT
    from provenance import collect as collect_provenance, EvidenceRefusal


BUILD = {
    "app": ("service/Dockerfile", None, ()),
    "gateway": ("deploy/asterisk/Dockerfile", "gateway", ()),
    "terminal": ("terminal-emu/Dockerfile", None, ()),
    "reference": ("deploy/asterisk/Dockerfile", "reference", ()),
    "gateway_emu": ("deploy/asterisk/Dockerfile", "gateway-emu", ()),
    "gateway_co_lan": ("deploy/asterisk/Dockerfile", "gateway-co-lan", ("ADSI_NATIVE_MAIL=1",)),
    "gateway_native": ("deploy/asterisk/Dockerfile", "gateway-native", ("ADSI_NATIVE_MAIL=1",)),
    "postgres": ("deploy/postgres/Dockerfile", None, ()),
}
MODULE_COMPONENTS = {"gateway", "reference", "gateway_emu", "gateway_co_lan", "gateway_native"}
PLATFORM = "linux/amd64"
BUILDKIT = "moby/buildkit@sha256:baf6138eb8c37644800c7c913fba051e840ebb9ba13eaf92d92ef9a1712d0b4c"
BUILD_TIMEOUT_SECONDS = 3600


def command(*argv, capture=False, timeout=None, env=None):
    return subprocess.run(argv, cwd=ROOT, check=True, text=True, capture_output=capture, timeout=timeout, env=env)


def require_clean_source(revision, directory=None, include_ignored=False):
    directory = directory or ROOT
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=directory, text=True, timeout=10).strip()
    status = ['git', 'status', '--porcelain', *(['--ignored'] if include_ignored else [])]
    changed = subprocess.check_output(status, cwd=directory, timeout=10).strip()
    if actual != revision or changed:
        raise EvidenceRefusal('Build source checkout changed or is dirty.', 'build_source_changed',
                              {'revision_matches':actual == revision, 'checkout_changed':bool(changed)})


def prepare_build_context(directory, revision):
    context = directory / 'source-context'
    if context.exists():
        raise ValueError('Choose a fresh build context; existing source and outputs are retained.')
    command('git', 'worktree', 'add', '--detach', str(context.resolve()), revision, timeout=60)
    require_clean_source(revision, context, include_ignored=True)
    return context.resolve()


def repository_digest(tag: str, metadata: Path) -> str:
    repository = tag.rsplit(":", 1)[0]
    digest = json.loads(metadata.read_text(encoding='utf-8')).get('containerimage.digest', '')
    if re.fullmatch(r'sha256:[0-9a-f]{64}', digest) is None:
        raise ValueError('Build export has no immutable registry root digest.')
    reference = repository + '@' + digest
    raw_manifest(reference)
    return reference


def push_build(builder, tag, dockerfile, revision, metadata, *, target=None, build_args=(), context='.'):
    if re.fullmatch(r'127\.0\.0\.1:([1-9][0-9]{0,4})/[a-z0-9][a-z0-9_/-]*:[A-Za-z0-9_.-]+', tag) is None or \
            int(tag.split(':', 1)[1].split('/')[0]) > 65535:
        raise ValueError('Candidate build export requires a private loopback registry tag.')
    build = ['docker', 'buildx', 'build', '--builder', builder, '--platform', PLATFORM,
             '--provenance=mode=min,version=v1', '--metadata-file', str(metadata), '--file', str(dockerfile),
             '--output', f'type=image,name={tag},push=true,registry.insecure=true',
             '--label', f'org.opencontainers.image.revision={revision}',
             '--label', 'org.opencontainers.image.source=https://github.com/andrew867/CoinLine-ADSI']
    if target:
        build.extend(('--target', target))
    for value in build_args:
        build.extend(('--build-arg', value))
    context = Path(context).resolve()
    require_clean_source(revision, context, include_ignored=True)
    command(*build, str(context), timeout=BUILD_TIMEOUT_SECONDS,
            env={**os.environ, 'BUILDX_GIT_CHECK_DIRTY': '1', 'BUILDX_GIT_INFO': '1'})
    require_clean_source(revision, context, include_ignored=True)
    return repository_digest(tag, metadata)


@contextmanager
def candidate_builder(directory, registry):
    owner = uuid.uuid4().hex
    name = 'coinline-candidate-' + owner[:16]
    config = directory / 'buildkitd.toml'
    config.write_text('[registry.' + json.dumps(registry.split('/')[0]) + ']\n  http = true\n', encoding='utf-8')
    report = {'image': BUILDKIT, 'name': name, 'owner': owner, 'builds_completed': False, 'cleanup': {}}
    report_path = directory / 'builder-report.json'
    def save_report():
        pending = report_path.with_suffix('.partial.json')
        pending.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        pending.replace(report_path)
        public = {key: report[key] for key in
                  ('image', 'builds_completed', 'limits', 'cleanup', 'error_type', 'cleanup_error_type', 'refusal') if key in report}
        public_path = directory / 'builder-public-report.json'
        pending_public = public_path.with_suffix('.partial.json')
        pending_public.write_text(json.dumps(public, indent=2) + '\n', encoding='utf-8')
        pending_public.replace(public_path)
    save_report()
    attempted = False
    failure = None
    try:
        existing = subprocess.run(['docker', 'container', 'inspect', name], cwd=ROOT, capture_output=True, timeout=10)
        if existing.returncode == 0:
            raise ValueError('Candidate builder name already exists.')
        attempted = True
        command('docker', 'run', '-d', '--name', name, '--privileged', '--network', 'host',
                '--label', 'coinline.candidate.owner=' + owner,
                '--cpus', '1.5', '--memory', '2g', '--memory-swap', '2g',
                '--log-driver', 'json-file', '--log-opt', 'max-size=1m', '--log-opt', 'max-file=2',
                '--mount', f'type=volume,src={name}-state,dst=/var/lib/buildkit',
                '--mount', f'type=bind,src={config.resolve()},dst=/etc/buildkit/buildkitd.toml,readonly',
                BUILDKIT, '--config', '/etc/buildkit/buildkitd.toml',
                '--addr', 'unix:///run/buildkit/buildkitd.sock', timeout=180)
        ready = False
        for _ in range(6):
            probe = subprocess.run(['docker', 'exec', name, 'buildctl', 'debug', 'workers'],
                                   cwd=ROOT, capture_output=True, timeout=3)
            if probe.returncode == 0:
                ready = True
                break
            time.sleep(1)
        if not ready:
            raise ValueError('Candidate BuildKit did not become ready within its startup bound.')
        host = json.loads(command('docker', 'inspect', '--format', '{{json .HostConfig}}', name, capture=True, timeout=10).stdout)
        report['limits'] = {key: host[key] for key in ('NanoCpus', 'Memory', 'MemorySwap', 'NetworkMode', 'LogConfig')}
        if host['NanoCpus'] != 1500000000 or host['Memory'] != 2 * 1024**3 or host['MemorySwap'] != 2 * 1024**3:
            raise ValueError('Candidate BuildKit resource bounds differ.')
        if host['NetworkMode'] != 'host' or host['LogConfig'] != {'Type': 'json-file', 'Config': {'max-size': '1m', 'max-file': '2'}}:
            raise ValueError('Candidate BuildKit network or log bounds differ.')
        command('docker', 'buildx', 'create', '--name', name, '--driver', 'remote', 'docker-container://' + name, timeout=30)
        report['builder'] = command('docker', 'buildx', 'inspect', '--builder', name, capture=True, timeout=30).stdout
        yield name
        report['builds_completed'] = True
    except BaseException as error:
        failure = error
        report['error_type'] = type(error).__name__
        report['refusal'] = {'code':getattr(error,'code','unclassified'),
                             'component':getattr(error,'producer_component',None),
                             'phase':getattr(error,'producer_phase',None),
                             'evidence':getattr(error,'diagnostic',{})}
        raise
    finally:
        cleanup_error = None
        if attempted:
            try:
                state = subprocess.run(['docker', 'inspect', name],
                                       cwd=ROOT, capture_output=True, text=True, timeout=10)
                if state.returncode == 0:
                    inspected = json.loads(state.stdout)[0]
                    if (inspected['Config'].get('Labels') or {}).get('coinline.candidate.owner') != owner:
                        raise ValueError('Refusing to stop a builder with different ownership.')
                    value = inspected['State']
                    if value['Running']:
                        command('docker', 'stop', '--time', '10', inspected['Id'], timeout=20)
                        value = json.loads(command('docker', 'inspect', '--format', '{{json .State}}', inspected['Id'],
                                                   capture=True, timeout=10).stdout)
                    report['cleanup'] = {key: value[key] for key in ('Running', 'ExitCode', 'OOMKilled', 'FinishedAt')}
                    if value['Running'] or value['OOMKilled']:
                        raise ValueError('Candidate BuildKit did not stop cleanly.')
                else:
                    report['cleanup'] = {'not_found_after_creation_attempt': True}
                    if report['builds_completed']:
                        raise ValueError('Candidate BuildKit final state is unavailable.')
            except Exception as error:
                cleanup_error = error
                report['cleanup_error_type'] = type(error).__name__
        save_report()
        if cleanup_error is not None and failure is None:
            raise cleanup_error


def raw_manifest(ref: str) -> dict:
    repository, digest = ref.split("@", 1)
    if repository.startswith("127.0.0.1:"):
        address, name = repository.split("/", 1)
        connection = http.client.HTTPConnection("127.0.0.1", int(address.split(":")[1]), timeout=10)
        try:
            connection.request("GET", f"/v2/{name}/manifests/{digest}", headers={"Accept": ",".join((
                "application/vnd.oci.image.index.v1+json", "application/vnd.oci.image.manifest.v1+json",
                "application/vnd.docker.distribution.manifest.list.v2+json", "application/vnd.docker.distribution.manifest.v2+json"))})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("Loopback registry did not return the requested manifest.")
            payload = response.read(2_000_000)
        finally:
            connection.close()
        if "sha256:" + hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError("Registry manifest did not match the requested digest.")
        return json.loads(payload)
    return json.loads(command("docker", "buildx", "imagetools", "inspect", "--raw", ref, capture=True).stdout)


def record(ref: str, revision: str, component: str, directory: Path) -> dict:
    info = json.loads(command("docker", "image", "inspect", "--format", "{{json .}}", ref, capture=True).stdout)
    if f"{info['Os']}/{info['Architecture']}" != PLATFORM:
        raise EvidenceRefusal("Image does not match the candidate platform.", 'runtime_platform_mismatch')
    if (info["Config"].get("Labels") or {}).get("org.opencontainers.image.revision") != revision:
        observed = (info['Config'].get('Labels') or {}).get('org.opencontainers.image.revision')
        safe = observed if isinstance(observed,str) and re.fullmatch(r'[0-9a-f]{40}(?:-dirty)?',observed) else None
        raise EvidenceRefusal("Image revision label differs from the candidate source commit.", 'runtime_revision_mismatch',
                              {'expected_revision':revision,'observed_revision':safe})
    repository, digest = ref.split("@", 1)
    manifest = raw_manifest(ref)
    if "manifests" in manifest:
        matching = [item["digest"] for item in manifest["manifests"] if item.get("platform", {}).get("os") == "linux"
                    and item.get("platform", {}).get("architecture") == "amd64"]
        if len(matching) != 1:
            raise ValueError("Candidate index lacks a unique Linux amd64 image.")
        platform_digest = matching[0]
    else:
        platform_digest = digest
    result = {"repository": repository, "digest": digest, "revision": revision,
              "platforms": [{"os": "linux", "architecture": "amd64", "digest": platform_digest}]}
    if component in MODULE_COMPONENTS:
        listing = command("docker", "run", "--rm", "--entrypoint", "cat", ref, "/opt/coinline/modules", capture=True).stdout
        if not listing.strip():
            raise ValueError("Gateway module inventory is empty.")
        asset = directory / f"{component}.modules.txt"
        with asset.open("x", encoding="utf-8", newline="\n") as output:
            output.write(listing)
        result["module_inventory"] = {"name": asset.name, "sha256": sha256(asset)}
    return result


def inventory(ref: str, component: str, directory: Path) -> list[dict]:
    commands = {"packages": ("dpkg-query", "-W", "-f", "${binary:Package}\t${Version}\n")}
    if component == "app":
        commands["python"] = ("python", "-m", "pip", "--disable-pip-version-check", "freeze")
        commands["pgdriver"] = ("python", "-c", "import json; from psycopg import pq; print(json.dumps({'implementation':pq.__impl__,'libpq_version':pq.version()}))")
    assets = []
    for kind, (entrypoint, *args) in commands.items():
        listing = command("docker", "run", "--rm", "--entrypoint", entrypoint, ref, *args, capture=True).stdout
        if not listing.strip():
            raise ValueError("Runtime inventory is empty.")
        asset = directory / f"{component}.{kind}.txt"
        with asset.open("x", encoding="utf-8", newline="\n") as output:
            output.write("\n".join(sorted(listing.splitlines())) + "\n")
        assets.append({"name": asset.name, "sha256": sha256(asset)})
    return assets


def record_provenance(component, directory, name):
    statements = collect_provenance(component, raw_manifest)
    if not statements:
        raise ValueError('Candidate build has no source-linked build provenance.')
    (directory / (name + '.build-provenance.json')).write_text(json.dumps(statements, indent=2) + '\n', encoding='utf-8')
    return statements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, help="127.0.0.1:PORT/local-namespace")
    parser.add_argument("--output", type=Path, required=True, help="New candidate manifest path in an ignored work directory")
    parser.add_argument("--profiles", nargs="+", choices=tuple(PROFILES), default=["standard"])
    args = parser.parse_args()
    if not re.fullmatch(r"127\.0\.0\.1:([1-9][0-9]{0,4})/[a-z0-9][a-z0-9_/-]*", args.registry) or int(args.registry.split(":", 1)[1].split("/", 1)[0]) > 65535:
        parser.error("Use a loopback-only registry namespace for candidate staging.")
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Choose a new candidate manifest in an existing work directory.")
    if command("git", "status", "--porcelain", capture=True).stdout.strip():
        parser.error("Commit the exact candidate source before building.")
    commit = command("git", "rev-parse", "HEAD", capture=True).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid source revision.")
    source = args.output.parent / "source.tar.gz"
    if source.exists():
        raise ValueError("Choose a fresh candidate source bundle path.")
    command("git", "archive", "--format=tar.gz", "--prefix=coinline-adsi/", f"--output={source.resolve()}", commit)
    needed = {"app", "gateway", "terminal", "reference", "postgres", *(PROFILES[profile][1] for profile in args.profiles)}
    components = {}
    inventories = {}
    with candidate_builder(args.output.parent, args.registry) as builder:
        context = prepare_build_context(args.output.parent, commit)
        for component in BUILD:
            if component not in needed:
                continue
            dockerfile, target, build_args = BUILD[component]
            tag = f"{args.registry}/{component.replace('_', '-')}:{commit[:12]}"
            metadata = args.output.parent / (component + '.build-metadata.json')
            phase = 'export'
            try:
                ref = push_build(builder, tag, context / dockerfile, commit, metadata,
                                 target=target, build_args=build_args, context=context)
                phase = 'pull'
                command('docker', 'pull', ref)
                phase = 'runtime_identity'
                components[component] = record(ref, commit, component, args.output.parent)
                phase = 'provenance'
                record_provenance(components[component], args.output.parent, component)
                phase = 'inventory'
                inventories[component] = inventory(ref, component, args.output.parent)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                error.producer_component = component
                error.producer_phase = phase
                raise
            print(f"Recorded candidate component {component}.", flush=True)

    require_clean_source(commit, context, include_ignored=True)
    migration_files = sorted((context / "service/coinline_adsi/migrations").glob("*.sql"))
    schema_identity = hashlib.sha256("\n".join(f"{path.name}:{sha256(path)}" for path in migration_files).encode()).hexdigest()
    candidate = {"candidate_version": 1, "candidate_only": True, "source_commit": commit,
                 "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                 "profiles": sorted(set(args.profiles)), "components": components, "runtime_inventory": inventories,
                 "source_bundle": {"name": source.name, "sha256": sha256(source)},
                 "shadybank_contract": json.loads((context / "deploy/shadybank-contract.json").read_text(encoding="utf-8")),
                 "compose": {"files": {name: sha256(context / name) for name in sorted(COMPOSE_FILES)},
                             "compose_minimum": "2.24.4", "python_minimum": "3.11",
                             "schema_version": f"sha256:{schema_identity}", "graph_version": 1}}
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(candidate, output, indent=2, sort_keys=True)
        output.write("\n")
    print("Unqualified candidate recorded; no release tag or publication created.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Candidate staging failed ({type(error).__name__}).", file=sys.stderr)
        raise SystemExit(1)
