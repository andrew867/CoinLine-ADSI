"""Collect exact-image SBOMs, license texts, provenance and scan findings.

Collection produces review evidence. A scan or an inventory alone does not
approve redistribution or resolve corresponding-source requirements.
"""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import tarfile


def syft_environment():
    return {**os.environ, 'SYFT_CHECK_FOR_APP_UPDATE': 'false',
            'SYFT_FILE_METADATA_SELECTION': 'all', 'SYFT_FILE_METADATA_DIGESTS': 'sha1,sha256'}


def collect_spdx(program, reference, output):
    # Package file claims alone need not contain measured native file digests.
    subprocess.run([str(program), 'scan', 'docker:' + reference, '-o', 'spdx-json=' + str(output)],
                   env=syft_environment(), capture_output=True, check=True, timeout=600)
    return json.loads(output.read_text(encoding='utf-8'))

if __package__:
    from .alpha_manifest import sha256
    from .build_candidate import raw_manifest
    from .init_lab import ROOT
    from .runtime_presence import collect as runtime_presence
    from .kerberos_materials import collect as kerberos_materials
else:
    from alpha_manifest import sha256
    from build_candidate import raw_manifest
    from init_lab import ROOT
    from runtime_presence import collect as runtime_presence
    from kerberos_materials import collect as kerberos_materials


DEBIAN_SOURCES = r'''
set -eu
mkdir -p /tmp/coinline-source-bundle
cd /tmp/coinline-source-bundle
dpkg-query -W -f='${source:Package}\t${source:Version}\n' | sort -u > packages.tsv
for file in /etc/apt/sources.list.d/*.sources; do
    if [ -f "$file" ]; then sed -i 's/^Types: deb$/Types: deb deb-src/' "$file"; fi
done
for file in /etc/apt/sources.list.d/*.list; do
    if [ -f "$file" ]; then awk '$1=="deb" {$1="deb-src"; print}' "$file" >> /etc/apt/sources.list.d/coinline-source.list; fi
done
apt-get update >&2
while IFS="$(printf '\t')" read -r package version; do
    mkdir -p "$package"
    cd "$package"
    retained=/usr/share/coinline-krb5/source
    if [ "$package" = krb5 ] && [ -d "$retained" ]; then
        descriptor="$retained/krb5_${version}.dsc"
        if [ -f "$descriptor" ] && grep -Fx "Version: $version" "$descriptor" >/dev/null \
            && grep -Fx 'Source: krb5' "$descriptor" >/dev/null; then
            cp "$retained/"* .
            printf '%s\t%s\tOK\n' "$package" "$version" >> ../source-status.tsv
        else
            printf '%s\t%s\tMISSING\n' "$package" "$version" >> ../source-status.tsv
        fi
    elif apt-get source --download-only "$package=$version" >&2; then
        printf '%s\t%s\tOK\n' "$package" "$version" >> ../source-status.tsv
    else
        printf '%s\t%s\tMISSING\n' "$package" "$version" >> ../source-status.tsv
    fi
    cd ..
done < packages.tsv
tar -czf - .
'''


NOTICE_COMMAND = r'''
set -eu
notice_paths=$(mktemp)
trap 'rm -f -- "$notice_paths"' EXIT
printf '%s\0' /usr/share/doc /usr/share/common-licenses > "$notice_paths"
for root in /usr/local/lib/python*; do
    if [ -d "$root" ]; then
        find "$root" -type f \( -iname 'LICENSE*' -o -iname 'COPYING*' -o -iname 'NOTICE*' -o -name 'AUTHORS' \) -print0 >> "$notice_paths"
    fi
done
tar --null -T "$notice_paths" -czf -
'''


def blob(repository, digest):
    host, name = repository.split("/", 1)
    if not host.startswith("127.0.0.1:"):
        raise ValueError("Provenance collector requires the private candidate registry.")
    connection = http.client.HTTPConnection(host, timeout=30)
    try:
        connection.request("GET", f"/v2/{name}/blobs/{digest}")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Candidate attestation blob unavailable.")
        payload = response.read(16 * 1024 * 1024)
    finally:
        connection.close()
    if "sha256:" + hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Candidate attestation blob hash differs.")
    return payload


def attestations(component):
    ref = component["repository"] + "@" + component["digest"]
    index = raw_manifest(ref)
    statements = []
    platforms = {item["digest"] for item in component["platforms"]}
    for item in index.get("manifests", []):
        if item.get("annotations", {}).get("vnd.docker.reference.type") != "attestation-manifest":
            continue
        target = item["annotations"].get("vnd.docker.reference.digest")
        if target not in platforms:
            raise ValueError("Attestation refers to an unexpected platform image.")
        manifest = raw_manifest(component["repository"] + "@" + item["digest"])
        for layer in manifest["layers"]:
            if layer["mediaType"] != "application/vnd.in-toto+json":
                continue
            statement = json.loads(blob(component["repository"], layer["digest"]))
            if not any("sha256:" + subject.get("digest", {}).get("sha256", "") == target for subject in statement.get("subject", [])):
                raise ValueError("Provenance subject does not match the platform image.")
            statements.append(statement)
    return statements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New ignored review directory")
    parser.add_argument("--syft", required=True)
    parser.add_argument("--trivy", required=True)
    parser.add_argument("--sources", action="store_true", help="Collect matching Debian sources and the actual native build source stages")
    args = parser.parse_args()
    args.output.mkdir()
    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    if args.sources:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if revision != candidate["source_commit"] or subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
            raise ValueError("Build-source export requires the clean exact candidate source.")
    report = {"source_commit": candidate["source_commit"], "candidate_sha256": sha256(args.candidate),
              "candidate_only": True, "distribution_approved": False, "components": {}, "tools": {},
              "syft_file_metadata": {"selection": "all", "digests": ["sha1", "sha256"]}}
    for name, program in (("syft", args.syft), ("trivy", args.trivy)):
        result = subprocess.run([program, "version" if name == "syft" else "--version"], capture_output=True,
                                text=True, check=True, env=syft_environment() if name == 'syft' else None)
        report["tools"][name] = result.stdout.strip()
    try:
        for name, component in candidate["components"].items():
            ref = component["repository"] + "@" + component["digest"]
            record = report["components"][name] = {"image": ref, "assets": [], "blockers": []}
            print(f"Collecting distribution evidence: {name}", flush=True)
            def asset(path):
                record["assets"].append({"name": path.name, "sha256": sha256(path)})
            presence = args.output / f"{name}.runtime-presence.json"
            with presence.open("x", encoding="utf-8") as target:
                json.dump(runtime_presence(ref, candidate['source_commit']), target, indent=2)
            asset(presence)
            spdx = args.output / f"{name}.spdx.json"
            data = collect_spdx(args.syft, ref, spdx)
            if data.get("spdxVersion") != "SPDX-2.3" or not data.get("packages"):
                raise ValueError("Incomplete image software bill of materials.")
            record["sbom_packages"] = len(data["packages"])
            record["unknown_license_packages"] = sorted({p["name"] for p in data["packages"] if p.get("licenseDeclared") in (None, "NOASSERTION", "NONE")})
            asset(spdx)
            licenses = args.output / f"{name}.notices.tar.gz"
            with licenses.open("xb") as target:
                subprocess.run(["docker", "run", "--rm", "--pull", "never", "--network", "none", "--read-only",
                                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=8m", "--cap-drop", "ALL",
                                "--security-opt", "no-new-privileges", "--entrypoint", "sh", ref, "-c",
                                NOTICE_COMMAND],
                               stdout=target, stderr=subprocess.PIPE, check=True, timeout=120)
            asset(licenses)
            provenance = attestations(component) if component["repository"].startswith("127.0.0.1:") else []
            proof = args.output / f"{name}.provenance.json"
            proof.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
            asset(proof)
            if not provenance:
                record["blockers"].append("No verified build provenance attached to the image.")
            scan = args.output / f"{name}.scan.json"
            subprocess.run([args.trivy, "image", "--image-src", "docker", "--scanners", "vuln,secret,license", "--format", "json", "--output", str(scan), ref],
                           capture_output=True, check=True, timeout=900)
            result = json.loads(scan.read_text(encoding="utf-8"))
            asset(scan)
            findings = [v for item in result.get("Results", []) for v in item.get("Vulnerabilities", [])]
            record["high_critical"] = [{"id": v["VulnerabilityID"], "package": v["PkgName"], "version": v["InstalledVersion"],
                                        "severity": v["Severity"], "fixed_version": v.get("FixedVersion", ""), "status": v.get("Status", "")}
                                       for v in findings if v["Severity"] in ("HIGH", "CRITICAL")]
            record["secret_findings"] = sum(len(item.get("Secrets", [])) for item in result.get("Results", []))
            if record["high_critical"]:
                record["blockers"].append("High or critical vulnerability findings require disposition.")
            if record["secret_findings"]:
                record["blockers"].append("Secret findings require nonprinting review.")
            if args.sources:
                source = args.output / f"{name}.debian-source.tar.gz"
                with source.open("xb") as target, (args.output / f"{name}.source-download.log").open("xb") as log:
                    subprocess.run(["docker", "run", "--rm", "--user", "0", "--entrypoint", "sh", ref, "-c", DEBIAN_SOURCES],
                                   stdout=target, stderr=log, check=True, timeout=1800)
                with tarfile.open(source) as package:
                    status = package.extractfile("./source-status.tsv").read().decode().splitlines()
                record["source_packages"] = len(status)
                record["missing_debian_sources"] = [line.split("\t")[:2] for line in status if line.endswith("\tMISSING")]
                asset(source)
                if record["missing_debian_sources"]:
                    record["blockers"].append("Exact Debian source versions are unavailable from the configured repository.")
                if name in ('app', 'postgres'):
                    for material in kerberos_materials(ref, ROOT, args.output, name):
                        asset(material)
            record["blockers"].append("Exact corresponding-source and license coverage requires recorded review.")
        if args.sources:
            for name, dockerfile in (("asterisk", "deploy/asterisk/Dockerfile"), ("terminal", "terminal-emu/Dockerfile"),
                                     ("gosu", "deploy/postgres/Dockerfile")):
                directory = args.output / f"{name}-source"
                subprocess.run(["docker", "build", "--platform", "linux/amd64", "-f", dockerfile, "--target", "source-export",
                                "--output", f"type=local,dest={directory.resolve()}", "."], cwd=ROOT, capture_output=True, check=True, timeout=1800)
                report[name + "_build_source"] = [{"name": path.name, "sha256": sha256(path)} for path in directory.iterdir()]
    finally:
        path = args.output / "review.json"
        with path.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
    print("Image evidence collected; review.json retains unresolved distribution gates.")


if __name__ == "__main__":
    main()
