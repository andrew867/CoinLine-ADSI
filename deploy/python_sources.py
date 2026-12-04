"""Collect hash-verified published Python source distributions for an exact image."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

import httpx

if __package__:
    from .wheel_sources import collect as collect_native
else:
    from wheel_sources import collect as collect_native


def download(client, url, target, expected=None):
    if urlsplit(url).hostname not in ("files.pythonhosted.org", "www.python.org"):
        raise ValueError("Unexpected source distribution host.")
    digest = hashlib.sha256()
    size = 0
    with target.open("xb") as output, client.stream("GET", url) as response:
        response.raise_for_status()
        for block in response.iter_bytes():
            size += len(block)
            if size > 128 * 1024 * 1024:
                raise ValueError("Source archive exceeds collection limit.")
            output.write(block)
            digest.update(block)
    actual = digest.hexdigest()
    if expected and actual != expected:
        raise ValueError("Source distribution hash differs from published metadata.")
    return {"name": target.name, "sha256": actual, "url": url}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if "@sha256:" not in args.image:
        parser.error("Select an immutable application image.")
    args.output.mkdir()
    probe = "import json,importlib.metadata,platform; print(json.dumps({'python':platform.python_version(),'packages':{d.metadata['Name']:d.version for d in importlib.metadata.distributions()}}))"
    info = json.loads(subprocess.check_output(["docker", "run", "--rm", "--network", "none", "--entrypoint", "python", args.image, "-c", probe], text=True))
    report = {"image": args.image, "assets": [], "missing": []}
    with httpx.Client(timeout=60, follow_redirects=True, trust_env=False) as client:
        for name, version in sorted(info["packages"].items()):
            metadata = client.get(f"https://pypi.org/pypi/{name}/{version}/json").raise_for_status().json()
            choices = [item for item in metadata["urls"] if item["packagetype"] == "sdist"]
            if len(choices) != 1:
                report["missing"].append({"package": name, "version": version, "reason": "No unique published source distribution."})
                continue
            source = choices[0]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", source["filename"]):
                raise ValueError("Invalid source filename.")
            asset = download(client, source["url"], args.output / source["filename"], source["digests"]["sha256"])
            report["assets"].append({"package": name, "version": version, **asset})
        version = info["python"]
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise ValueError("Unexpected Python runtime version.")
        # Retain upstream runtime source too. Its local hash is recorded; the
        # signed upstream release identity requires distribution review.
        url = f"https://www.python.org/ftp/python/{version}/Python-{version}.tar.xz"
        report["assets"].append({"package": "CPython", "version": version,
                                  **download(client, url, args.output / f"Python-{version}.tar.xz")})
    with (args.output / "source-manifest.json").open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    native = collect_native(args.image, args.output / 'native', report)
    print(f"Collected {len(report['assets'])} Python source archives; missing {len(report['missing'])}.")
    print(f"Collected {len(native['assets'])} native source identities; missing notices {len(native['missing'])}.")
    if report['missing'] or native['missing']:
        raise SystemExit('Source and notice collection is incomplete; review retained manifests.')


if __name__ == "__main__":
    main()
