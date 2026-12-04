"""Validate an approved release record and local evidence before publication."""

import argparse
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, FormatChecker

if __package__:
    from .alpha_manifest import PROFILES, compose_hashes, install_images, require, sha256
    from .init_lab import ROOT
else:
    from alpha_manifest import PROFILES, compose_hashes, install_images, require, sha256
    from init_lab import ROOT


def asset_inventory(document: dict) -> dict:
    chain = document['supply_chain']
    assets = [document['compose']['bundle'], document['compose']['source_bundle'], document['verification']['report'],
              *chain['sboms'], *chain['provenance'], chain['notices'], *chain['source_distribution'], chain['review_report']]
    assets.extend(component['module_inventory'] for component in document['components'].values() if 'module_inventory' in component)
    assets.extend(asset for companion in document['companions'].values() for asset in companion['artifacts'])
    if document['previous_release']:
        assets.append(document['previous_release']['manifest'])
    result = {}
    for asset in assets:
        require(asset['name'] not in result or result[asset['name']] == asset, 'Conflicting release asset identity.')
        result[asset['name']] = asset
    return result


def validate(manifest: Path, root: Path, commit: str, tag: str, namespace: str) -> dict:
    document = json.loads(manifest.read_text(encoding="utf-8"))
    schema = json.loads((root / "docs/spec/alpha-manifest.schema.json").read_text(encoding="utf-8"))
    require(Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(document), "Release schema is invalid.")
    require(document["source_commit"] == commit and document["release_tag"] == tag, "Release source or tag differs.")
    for name, component in document["components"].items():
        if name != "postgres" or component["repository"] == f"{namespace}/postgres":
            require(component["repository"] == f"{namespace}/{name.replace('_', '-')}", "Component not in the approved publication namespace.")
            require(component["revision"] == commit, "Component source revision differs.")
        else:
            require(component["repository"] in ("postgres", "docker.io/library/postgres"), "Unexpected PostgreSQL repository.")
    compose_hashes(root, document["compose"]["files"], ())
    for profile, (name, _, _, *_) in PROFILES.items():
        if document["profiles"][name]["status"] == "supported":
            install_images(manifest, root, profile, "linux/amd64")
    cases = document["verification"]["cases"]
    for profile in document["profiles"].values():
        require(all(cases[case] == "PASS" for case in profile["evidence"]), "Profile cites an unpassed case.")
    chain = document["supply_chain"]
    assets = list(asset_inventory(document).values())
    for asset in assets:
        path = manifest.parent / asset["name"]
        require(path.is_file() and not path.is_symlink() and sha256(path) == asset["sha256"], f"Missing or mismatched release asset: {asset['name']}")
    require({path.name for path in manifest.parent.iterdir()} == {manifest.name, *(asset["name"] for asset in assets)},
            "Approved release directory contains unlisted files.")
    report = json.loads((manifest.parent / document["verification"]["report"]["name"]).read_text(encoding="utf-8"))
    require(report.get("candidate_only") is False and report.get("source_commit") == commit and report.get("cases") == cases and
            report.get("ci_run") == document["verification"]["ci_run"] and
            report.get("components") == {name: value["digest"] for name, value in document["components"].items()},
            "Approval report does not match the exact source, images, CI run and gate set.")
    review = json.loads((manifest.parent / chain["review_report"]["name"]).read_text(encoding="utf-8"))
    require(review.get("distribution_approved") is True and review.get("unresolved") == [] and
            review.get("source_commit") == commit and
            review.get("components") == {name: value["digest"] for name, value in document["components"].items()},
            "Distribution review has unresolved findings or differs from the candidate.")
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--namespace", required=True)
    args = parser.parse_args()
    try:
        validate(args.manifest, ROOT, args.commit, args.tag, args.namespace)
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"Release rejected: {error}", file=sys.stderr)
        raise SystemExit(1)
    print("Release manifest and local evidence validated; publication authority and registry checks are separate.")


if __name__ == "__main__":
    main()
