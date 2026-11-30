"""Build and record an unqualified alpha digest set in a loopback registry.

This tool never creates Git tags, release records or public registry images.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .alpha_manifest import COMPOSE_FILES, PROFILES, sha256
    from .init_lab import ROOT
else:
    from alpha_manifest import COMPOSE_FILES, PROFILES, sha256
    from init_lab import ROOT


BUILD = {
    "app": ("service/Dockerfile", None, ()),
    "gateway": ("deploy/asterisk/Dockerfile", "gateway", ()),
    "terminal": ("terminal-emu/Dockerfile", None, ()),
    "reference": ("deploy/asterisk/Dockerfile", "reference", ()),
    "gateway_emu": ("deploy/asterisk/Dockerfile", "gateway-emu", ()),
    "gateway_co_lan": ("deploy/asterisk/Dockerfile", "gateway-co-lan", ("ADSI_NATIVE_MAIL=1",)),
    "gateway_native": ("deploy/asterisk/Dockerfile", "gateway-native", ("ADSI_NATIVE_MAIL=1",)),
}
MODULE_COMPONENTS = {"gateway", "reference", "gateway_emu", "gateway_co_lan", "gateway_native"}
PLATFORM = "linux/amd64"
POSTGRES = "docker.io/library/postgres@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7"


def command(*argv, capture=False):
    return subprocess.run(argv, cwd=ROOT, check=True, text=True, capture_output=capture)


def repository_digest(tag: str) -> str:
    repository = tag.rsplit(":", 1)[0]
    refs = json.loads(command("docker", "image", "inspect", "--format", "{{json .RepoDigests}}", tag, capture=True).stdout)
    matches = [ref for ref in refs if ref.split("@", 1)[0] in (repository, f"docker.io/library/{repository}")]
    if len(matches) != 1 or not re.search(r"@sha256:[0-9a-f]{64}$", matches[0]):
        raise ValueError("Image does not have one recorded repository digest.")
    return matches[0]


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
        raise ValueError("Image does not match the candidate platform.")
    if component != "postgres" and (info["Config"].get("Labels") or {}).get("org.opencontainers.image.revision") != revision:
        raise ValueError("Image revision label differs from the candidate source commit.")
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
    needed = {"app", "gateway", "terminal", "reference", *(PROFILES[profile][1] for profile in args.profiles)}
    components = {}
    inventories = {}
    for component in BUILD:
        if component not in needed:
            continue
        dockerfile, target, build_args = BUILD[component]
        tag = f"{args.registry}/{component.replace('_', '-')}:{commit[:12]}"
        build = ["docker", "build", "--platform", PLATFORM, "--tag", tag, "--file", dockerfile,
                 "--label", f"org.opencontainers.image.revision={commit}",
                 "--label", "org.opencontainers.image.source=https://github.com/andrew867/CoinLine-ADSI"]
        if target:
            build.extend(("--target", target))
        for value in build_args:
            build.extend(("--build-arg", value))
        command(*build, ".")
        command("docker", "push", tag)
        ref = repository_digest(tag)
        components[component] = record(ref, commit, component, args.output.parent)
        inventories[component] = inventory(ref, component, args.output.parent)
        print(f"Recorded candidate component {component}.", flush=True)

    command("docker", "pull", "--platform", PLATFORM, POSTGRES)
    components["postgres"] = record(POSTGRES, POSTGRES.split("@", 1)[1], "postgres", args.output.parent)
    inventories["postgres"] = inventory(POSTGRES, "postgres", args.output.parent)
    migration_files = sorted((ROOT / "service/coinline_adsi/migrations").glob("*.sql"))
    schema_identity = hashlib.sha256("\n".join(f"{path.name}:{sha256(path)}" for path in migration_files).encode()).hexdigest()
    candidate = {"candidate_version": 1, "candidate_only": True, "source_commit": commit,
                 "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                 "profiles": sorted(set(args.profiles)), "components": components, "runtime_inventory": inventories,
                 "source_bundle": {"name": source.name, "sha256": sha256(source)},
                 "shadybank_contract": json.loads((ROOT / "deploy/shadybank-contract.json").read_text(encoding="utf-8")),
                 "compose": {"files": {name: sha256(ROOT / name) for name in sorted(COMPOSE_FILES)},
                             "compose_minimum": "2.24.4", "python_minimum": "3.11",
                             "schema_version": f"sha256:{schema_identity}", "graph_version": 1}}
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(candidate, output, indent=2, sort_keys=True)
        output.write("\n")
    print("Unqualified candidate recorded; no release tag or publication created.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Candidate staging failed ({type(error).__name__}).", file=sys.stderr)
        raise SystemExit(1)
