"""Fail on selected private artifacts and credential markers in tracked source.

This is a narrow nonprinting preflight, not a replacement for a release secret
scanner, Git history inspection or image-layer review.
"""

from pathlib import Path, PurePosixPath
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {".pcap", ".pcapng", ".wav", ".pcm", ".rom", ".bin", ".db", ".sqlite", ".zip"}
MARKERS = (
    ("private key", re.compile(rb"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY")),
    ("GitHub token", re.compile(rb"(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("HeadlineFeed token", re.compile(rb"hlf_[0-9a-f]{24,}")),
    ("model token", re.compile(rb"sk-(?:proj-)?[A-Za-z0-9_-]{30,}")),
)


def inspect(relative: str, content: bytes) -> list[str]:
    path = PurePosixPath(relative)
    findings = []
    if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example") or path.suffix.lower() in FORBIDDEN_SUFFIXES:
        findings.append("private artifact type")
    if set(path.parts[:-1]) & {"build", "runs", "local", "output", "node_modules"}:
        findings.append("local output directory")
    for label, pattern in MARKERS:
        if pattern.search(content):
            findings.append(label)
    return findings


def main():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0")
    failures = 0
    for relative in filter(None, paths):
        path = ROOT / relative
        categories = ["symlink"] if path.is_symlink() else inspect(relative, path.read_bytes())
        for category in categories:
            # Only report a tracked filename and category, never matched bytes.
            print(f"Release source preflight: {relative}: {category}")
            failures += 1
    if failures:
        raise SystemExit(1)
    print("Tracked-source private artifact and credential-marker preflight passed.")


if __name__ == "__main__":
    main()
