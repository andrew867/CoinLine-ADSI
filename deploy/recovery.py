"""Encrypted, bounded recovery of an idle standard alpha laboratory.

The archive is authenticated before restore and plaintext stays in memory.
The key file must be protected separately from the encrypted backup.
"""

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from datetime import datetime, timezone

from cryptography.fernet import Fernet

if __package__:
    from .alpha_manifest import candidate_images, sha256
    from .bootstrap import isolated_environment
    from .init_lab import ROOT, settings
else:
    from alpha_manifest import candidate_images, sha256
    from bootstrap import isolated_environment
    from init_lab import ROOT, settings


LIMIT = 128 * 1024 * 1024
VOLUMES = {"provider-cache": "ADSI provider snapshots and request budgets", "terminal": "standalone resident feature state"}
SNAPSHOT = r'''
import io, os, sys, tarfile
from pathlib import Path
root = Path('/state')
files = sorted(root.rglob('*'))
assert all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in files)
assert sum(p.stat().st_size for p in files if p.is_file()) < 128 * 1024 * 1024
with tarfile.open(fileobj=sys.stdout.buffer, mode='w|') as tar:
    for path in files:
        tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
'''
RESTORE = r'''
import io, os, sys, tarfile
from pathlib import Path, PurePosixPath
root = Path('/state')
assert not any(root.iterdir()), 'Restore requires an empty volume.'
payload = sys.stdin.buffer.read(128 * 1024 * 1024 + 1)
assert len(payload) <= 128 * 1024 * 1024
with tarfile.open(fileobj=io.BytesIO(payload)) as tar:
    members = tar.getmembers()
    assert sum(m.size for m in members) <= 128 * 1024 * 1024
    for m in members:
        p = PurePosixPath(m.name)
        assert not p.is_absolute() and '..' not in p.parts and (m.isfile() or m.isdir())
        assert m.uid in (0,10001,10002,10003) and m.gid >= 0
    for m in members:
        target = root / m.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if m.isdir(): target.mkdir(exist_ok=True)
        else:
            with target.open('xb') as output: output.write(tar.extractfile(m).read())
        os.chmod(target, m.mode & 0o777)
        os.chown(target, m.uid, m.gid)
'''


class Lab:
    def __init__(self, project, envfile, candidate):
        import re
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
            raise ValueError("Invalid project name.")
        self.project, self.envfile = project, envfile.resolve()
        self.environment = isolated_environment()
        platform = subprocess.check_output(["docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}"], text=True).strip()
        self.images, self.commit = candidate_images(candidate, ROOT, "standard", platform)
        self.environment.update(self.images)
        self.compose = ["docker", "compose", "-p", project, "--env-file", str(self.envfile), "-f", str(ROOT / "compose.yaml"), "--profile", "verify"]

    def run(self, *args, data=None, direct=False):
        result = subprocess.run([*([] if direct else self.compose), *args], input=data, cwd=ROOT, env=self.environment,
                                capture_output=True, check=True, timeout=180)
        return result.stdout

    def config(self):
        return json.loads(self.run("config", "--format", "json"))

    def volume(self, name):
        return self.config()["volumes"][name]["name"]

    def container(self, name):
        identifier = self.run("ps", "-aq", name).decode().strip()
        if not identifier:
            raise ValueError(f"Missing {name} service.")
        return json.loads(self.run("docker", "inspect", identifier, direct=True))[0]


def seal(entries: dict[str, bytes], key: bytes) -> bytes:
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as target:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.mode = 0o600
            info.size = len(data)
            target.addfile(info, io.BytesIO(data))
    if archive.tell() > LIMIT or sum(map(len, entries.values())) > LIMIT:
        raise ValueError("Alpha recovery is limited to 128 MiB; use a qualified larger-state backup procedure.")
    return Fernet(key).encrypt(archive.getvalue())


def unseal(payload: bytes, key: bytes) -> dict[str, bytes]:
    if len(payload) > LIMIT * 2:
        raise ValueError("Recovery input exceeds the alpha limit.")
    archive = Fernet(key).decrypt(payload)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as source:
        members = source.getmembers()
        allowed = {"record.json", "configuration.env", "database.dump", *(f"{name}.tar" for name in VOLUMES)}
        if len(members) != len(allowed) or {m.name for m in members} != allowed or any(not m.isfile() for m in members) or sum(m.size for m in members) > LIMIT:
            raise ValueError("Invalid recovery archive inventory.")
        return {m.name: source.extractfile(m).read() for m in members}


def write_private(path: Path, data: bytes):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(data)


def backup(args):
    lab = Lab(args.project, args.env_file, args.candidate)
    config = settings(lab.envfile)
    app = lab.container("app")
    runtime = dict(item.split("=", 1) for item in app["Config"]["Env"])
    if any(runtime.get(key) == "1" for key in ("ADSI_PRIVATE_BALANCES", "ADSI_LOCAL_PRIVATE_CALLS", "ADSI_LOCAL_BANK_ENROLLMENT")) or runtime.get("ADSI_SHADYBANK_MODE") == "live":
        raise ValueError("This alpha recovery procedure requires synthetic standard state.")
    if app["Config"]["Image"] != lab.images["ADSI_APP_IMAGE"]:
        raise ValueError("App does not match the selected immutable candidate.")
    channels = lab.run("exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf", "-rx", "core show channels count").decode()
    if "0 active channels" not in channels:
        raise ValueError("Recovery snapshot requires an idle laboratory.")
    terminals = lab.run("ps", "-q", "terminal-emu").decode().strip()
    if terminals:
        raise ValueError("Stop active terminal sessions before taking a consistent snapshot.")
    started = datetime.now(timezone.utc)
    lab.run("stop", "app")
    try:
        config.update({key: value for key, value in runtime.items() if key.startswith("ADSI_")})
        entries = {"configuration.env": "".join(f"{key}={value}\n" for key, value in sorted(config.items())).encode(),
                   "database.dump": lab.run("exec", "-T", "db", "pg_dump", "-U", "coinline", "-d", "coinline", "--format=custom", "--no-owner")}
        for name in VOLUMES:
            volume = lab.volume(name)
            # A named resident volume may never have been used. Create it only
            # for this selected project so its empty state is included.
            lab.run("docker", "volume", "create", volume, direct=True)
            entries[f"{name}.tar"] = lab.run("docker", "run", "--rm", "--user", "0", "--network", "none", "-v", f"{volume}:/state:ro",
                                            "--entrypoint", "python", lab.images["ADSI_APP_IMAGE"], "-c", SNAPSHOT, direct=True)
        record = {"recovery_version": 1, "created_utc": started.isoformat(), "source_commit": lab.commit,
                  "candidate_sha256": sha256(args.candidate), "images": lab.images,
                  "volumes": list(VOLUMES), "profile": "standard"}
        entries["record.json"] = json.dumps(record).encode()
        write_private(args.archive, seal(entries, args.key_file.read_bytes().strip()))
    finally:
        lab.run("start", "--wait", "app")
    print(json.dumps({"backup": "complete", "encrypted_sha256": sha256(args.archive), "created_utc": record["created_utc"], "state_groups": len(entries)}))


def restore(args):
    # Authenticate the complete encrypted backup before creating any resource.
    entries = unseal(args.archive.read_bytes(), args.key_file.read_bytes().strip())
    record = json.loads(entries["record.json"])
    lab = Lab(args.project, args.env_file, args.candidate)
    if record.get("recovery_version") != 1 or record.get("profile") != "standard" or record["candidate_sha256"] != sha256(args.candidate) or record["images"] != lab.images:
        raise ValueError("Restore with the exact backed-up candidate first; upgrade is a separate operation.")
    if lab.envfile.exists():
        raise ValueError("Restore requires a new environment file and project.")
    project_containers = lab.run("docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={args.project}", direct=True).strip()
    if project_containers:
        raise ValueError("Restore project already has containers.")
    config = {}
    for line in entries["configuration.env"].decode().splitlines():
        key, _, value = line.partition("=")
        config[key] = value
    config.update(ADSI_BOOTSTRAP_PROJECT=args.project, ADSI_BOOTSTRAP_PROFILE="standard", ADSI_DB_VOLUME=f"{args.project}_db",
                  ADSI_WEB_PORT=str(args.web_port), ADSI_SIP_PORT=str(args.sip_port), ADSI_BIND="127.0.0.1")
    write_private(lab.envfile, "".join(f"{key}={value}\n" for key, value in sorted(config.items())).encode())
    volumes = {name: lab.volume(name) for name in ("db", *VOLUMES)}
    existing = set(lab.run("docker", "volume", "ls", "-q", direct=True).decode().splitlines())
    if existing & set(volumes.values()):
        raise ValueError("Restore requires unused volumes; existing data was not changed.")
    for volume in volumes.values():
        lab.run("docker", "volume", "create", volume, direct=True)
    for name in VOLUMES:
        lab.run("docker", "run", "--rm", "-i", "--user", "0", "--network", "none", "-v", f"{volumes[name]}:/state",
                "--entrypoint", "python", lab.images["ADSI_APP_IMAGE"], "-c", RESTORE, data=entries[f"{name}.tar"], direct=True)
    lab.run("up", "-d", "--no-build", "--wait", "db", "gateway")
    lab.run("exec", "-T", "db", "pg_restore", "-U", "coinline", "-d", "coinline", "--no-owner", "--exit-on-error", data=entries["database.dump"])
    lab.run("up", "-d", "--no-build", "--wait", "app")
    print(json.dumps({"restore": "complete", "source_commit": lab.commit, "backup_created_utc": record["created_utc"], "ready": True}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("keygen", "backup", "restore"))
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--project")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--web-port", type=int, default=8080)
    parser.add_argument("--sip-port", type=int, default=5060)
    args = parser.parse_args()
    if args.action == "keygen":
        write_private(args.key_file, Fernet.generate_key() + b"\n")
        print("Recovery key created; protect it separately from the archive.")
        return
    if not all((args.project, args.env_file, args.candidate, args.archive)) or not (1 <= args.web_port <= 65535 and 1 <= args.sip_port <= 65535):
        parser.error("Supply an explicit project, environment, candidate, archive and valid ports.")
    try:
        (backup if args.action == "backup" else restore)(args)
    except Exception as error:
        # Subprocess output may contain private SQL or credentials; report only category.
        print(f"Recovery failed ({type(error).__name__}); resources and partial evidence retained.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
