"""Verify operator-approved draft assets without granting approval or publishing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlparse

import httpx
from jsonschema import Draft202012Validator, FormatChecker

if __package__:
    from .alpha_manifest import require, sha256
    from .init_lab import ROOT
    from .validate_release import asset_inventory, validate
else:
    from alpha_manifest import require, sha256
    from init_lab import ROOT
    from validate_release import asset_inventory, validate

MAX_ASSET = 2 * 1024**3
MAX_TOTAL = 16 * 1024**3


class GitHub:
    def __init__(self, token, client=None):
        require(bool(token), 'GitHub authentication is required for draft input.')
        self.token = token
        self.client = client or httpx.Client(base_url='https://api.github.com', trust_env=False,
                                             follow_redirects=False, timeout=30)

    def metadata(self, path):
        response = self.client.get(path, headers={'Authorization': 'Bearer ' + self.token,
                                                  'Accept': 'application/vnd.github+json'})
        response.raise_for_status()
        require(len(response.content) <= 2 * 1024**2, 'GitHub metadata exceeds bounds.')
        return response.json()

    def publish(self, repository, release_id):
        response = self.client.patch(f'/repos/{repository}/releases/{release_id}',
            headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json'},
            json={'draft': False, 'prerelease': True, 'make_latest': 'false'})
        response.raise_for_status()
        require(len(response.content) <= 2 * 1024**2, 'GitHub metadata exceeds bounds.')
        return response.json()

    def download(self, path, target, expected, size, deadline):
        require(0 <= size <= MAX_ASSET, 'Release asset exceeds the supported file bound.')
        headers = {'Authorization': 'Bearer ' + self.token, 'Accept': 'application/octet-stream'}
        digest, count = hashlib.sha256(), 0
        with target.open('xb') as output:
            for redirect in range(4):
                with self.client.stream('GET', path, headers=headers) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get('location', '')
                        parsed = urlparse(location)
                        require(parsed.scheme == 'https' and parsed.hostname is not None and
                                parsed.hostname.endswith('.githubusercontent.com') and not parsed.username and
                                not parsed.password and parsed.port in (None, 443), 'Unapproved asset redirect.')
                        path, headers = location, {}
                        continue
                    response.raise_for_status()
                    for chunk in response.iter_bytes(1024 * 1024):
                        require(time.monotonic() < deadline, 'Draft input download exceeded its time bound.')
                        count += len(chunk)
                        require(count <= size, 'Release asset length differs.')
                        digest.update(chunk)
                        output.write(chunk)
                    require(count == size and digest.hexdigest() == expected, 'Release asset content differs.')
                    return
        raise ValueError('Release asset redirect limit exceeded.')


def check_environment(github, repository):
    require(re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) is not None, 'Repository identity is invalid.')
    value = github.metadata(f'/repos/{repository}/environments/alpha-release')
    require(isinstance(value, dict) and value.get('name') == 'alpha-release',
            'Release environment is unavailable.')
    rules = value.get('protection_rules')
    require(isinstance(rules, list) and all(isinstance(rule, dict) and isinstance(rule.get('type'), str)
                                          for rule in rules), 'Release protection rules are malformed.')
    required = [rule for rule in rules if rule['type'] == 'required_reviewers']
    require(len(required) == 1, 'Release environment requires configured required reviewers.')
    reviewers = required[0].get('reviewers')
    require(isinstance(reviewers, list) and bool(reviewers), 'Required reviewers are missing or malformed.')
    for reviewer in reviewers:
        require(isinstance(reviewer, dict) and reviewer.get('type') in ('User', 'Team') and
                isinstance(reviewer.get('reviewer'), dict) and
                type(reviewer['reviewer'].get('id')) is int and reviewer['reviewer']['id'] > 0,
                'Required reviewer identity is malformed.')
    return {'name': value['name'], 'protection_rule_types': [rule['type'] for rule in rules],
            'required_reviewer_count': len(reviewers)}


def check_authorization(value, commit, manifest_sha):
    require(value == f'approve:{commit}:{manifest_sha}', 'Explicit exact-source/manifest authorization is required.')


def check_tag(github, repository, commit, tag):
    require(re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) is not None and
            re.fullmatch(r'[0-9a-f]{40}', commit) is not None and
            re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+', tag) is not None,
            'Tag/source identity is invalid.')
    value = github.metadata(f'/repos/{repository}/git/ref/tags/{tag}')
    require(isinstance(value, dict) and value.get('ref') == f'refs/tags/{tag}', 'Release tag reference differs.')
    for _ in range(5):
        target = value.get('object')
        require(isinstance(target, dict) and re.fullmatch(r'[0-9a-f]{40}', str(target.get('sha'))) is not None,
                'Release tag target is malformed.')
        if target.get('type') == 'commit':
            require(target['sha'] == commit, 'Release tag no longer resolves to the approved source.')
            return
        require(target.get('type') == 'tag', 'Release tag does not resolve to a commit.')
        value = github.metadata(f'/repos/{repository}/git/tags/{target["sha"]}')
        require(isinstance(value, dict) and value.get('sha') == target['sha'], 'Annotated tag identity differs.')
    raise ValueError('Release tag nesting exceeds the supported bound.')


def draft_inventory(value, commit, tag, published=False):
    require(isinstance(value, dict) and value.get('draft') is (not published) and value.get('prerelease') is True and
            value.get('tag_name') == tag and value.get('target_commitish') == commit,
            'Draft release source, tag or state differs.')
    result = {}
    assets = value.get('assets')
    require(isinstance(assets, list) and all(isinstance(asset, dict) for asset in assets), 'Release assets are malformed.')
    for asset in assets:
        name = asset.get('name', '')
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', name) is not None and
                name not in result and type(asset.get('id')) is int and asset['id'] > 0 and
                asset.get('state') == 'uploaded' and type(asset.get('size')) is int and
                0 <= asset['size'] <= MAX_ASSET, 'Unsafe, duplicate or incomplete draft asset.')
        result[name] = {key: asset.get(key) for key in ('id', 'name', 'size', 'state', 'digest')}
    require(sum(item['size'] for item in result.values()) <= MAX_TOTAL, 'Draft asset allowance exceeded.')
    require(len({item['id'] for item in result.values()}) == len(result), 'Duplicate release asset ID.')
    return result


def fetch(github, repository, release_id, manifest_sha, commit, tag, namespace, output, root=ROOT):
    require(re.fullmatch(r'[0-9a-f]{64}', manifest_sha) is not None, 'Manifest hash is invalid.')
    require(re.fullmatch(r'[0-9a-f]{40}', commit) is not None and
            re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+', tag) is not None, 'Source or tag is invalid.')
    require(type(release_id) is int and release_id > 0 and
            re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) is not None, 'Draft repository identity is invalid.')
    check_tag(github, repository, commit, tag)
    original = github.metadata(f'/repos/{repository}/releases/{release_id}')
    require(original.get('id') == release_id, 'Draft release ID differs.')
    assets = draft_inventory(original, commit, tag)
    require('coinline-release.json' in assets, 'Reviewed manifest is missing from draft.')
    require(assets['coinline-release.json']['size'] <= 2 * 1024**2, 'Release manifest exceeds bounds.')
    output.mkdir(parents=True)
    deadline = time.monotonic() + 1500

    def download(name, expected):
        asset = assets[name]
        require(asset.get('digest') == 'sha256:' + expected, 'Draft asset metadata differs from approved bytes.')
        github.download(f'/repos/{repository}/releases/assets/{asset["id"]}', output / name,
                        expected, asset['size'], deadline)

    download('coinline-release.json', manifest_sha)
    manifest = output / 'coinline-release.json'
    document = json.loads(manifest.read_text())
    schema = json.loads((root / 'docs/spec/alpha-manifest.schema.json').read_text())
    require(Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(document), 'Release schema is invalid.')
    required = asset_inventory(document)
    require('coinline-release.json' not in required and set(assets) == {'coinline-release.json', *required},
            'Draft release has missing or unlisted assets.')
    for name, asset in required.items():
        download(name, asset['sha256'])
    validate(manifest, root, commit, tag, namespace)
    final = github.metadata(f'/repos/{repository}/releases/{release_id}')
    require(final.get('id') == release_id and draft_inventory(final, commit, tag) == assets,
            'Draft changed during approval input retrieval.')
    check_tag(github, repository, commit, tag)
    return document, assets


def check_draft(github, repository, release_id, manifest, commit, tag, receipt, published=False):
    check_tag(github, repository, commit, tag)
    value = github.metadata(f'/repos/{repository}/releases/{release_id}')
    require(value.get('id') == release_id, 'Draft release ID differs.')
    assets = draft_inventory(value, commit, tag, published=published)
    require(assets == receipt.get('assets'), 'Release asset identities changed after approval.')
    check_asset_bytes(assets, manifest)
    check_tag(github, repository, commit, tag)
    return value


def check_asset_bytes(assets, manifest):
    document = json.loads(manifest.read_text())
    expected = {'coinline-release.json': {'sha256': sha256(manifest)}, **asset_inventory(document)}
    require(set(assets) == set(expected), 'Draft release has missing or unlisted assets.')
    for name, item in expected.items():
        require(assets[name]['digest'] == 'sha256:' + item['sha256'] and
                assets[name]['size'] == (manifest.parent / name).stat().st_size,
                'Draft assets changed after approval.')


def verify_receipt(receipt, manifest, commit, tag, run_id, repository):
    require(isinstance(receipt, dict) and receipt.get('repository') == repository and
            receipt.get('approval_run_id') == str(run_id) and receipt.get('source_commit') == commit and
            receipt.get('release_tag') == tag and receipt.get('manifest_sha256') == sha256(manifest) and
            type(receipt.get('draft_release_id')) is int and receipt['draft_release_id'] > 0,
            'Approval receipt does not match the exact authority run and assets.')
    assets = receipt.get('assets')
    require(isinstance(assets, dict) and all(isinstance(value, dict) for value in assets.values()),
            'Approval receipt has no verified asset identities.')
    validated = draft_inventory({'draft': True, 'prerelease': True, 'tag_name': tag,
                                 'target_commitish': commit, 'assets': list(assets.values())}, commit, tag)
    require(validated == assets, 'Approval receipt asset identities are malformed.')
    check_asset_bytes(assets, manifest)


def publish(github, repository, receipt, manifest, commit, tag, run_id):
    verify_receipt(receipt, manifest, commit, tag, run_id, repository)
    validate(manifest, ROOT, commit, tag, 'ghcr.io/' + repository.lower())
    check_environment(github, repository)
    release_id = receipt['draft_release_id']
    check_draft(github, repository, release_id, manifest, commit, tag, receipt)
    result = github.publish(repository, release_id)
    require(isinstance(result, dict) and result.get('id') == release_id and
            draft_inventory(result, commit, tag, published=True) == receipt['assets'],
            'Publication response differs; reconcile release state before any retry.')
    final = check_draft(github, repository, release_id, manifest, commit, tag, receipt, published=True)
    return {'release_id': final['id'], 'source_commit': commit, 'release_tag': tag,
            'manifest_sha256': sha256(manifest), 'assets': receipt['assets'],
            'published_prerelease_verified': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    env = sub.add_parser('environment')
    env.add_argument('--repository', required=True)
    acquire = sub.add_parser('fetch')
    for name in ('repository', 'commit', 'tag', 'namespace', 'manifest-sha256'):
        acquire.add_argument('--' + name, required=True)
    acquire.add_argument('--draft-release-id', type=int, required=True)
    acquire.add_argument('--output', type=Path, required=True)
    acquire.add_argument('--receipt', type=Path, required=True)
    acquire.add_argument('--approval-run-id', required=True)
    check = sub.add_parser('receipt')
    for name in ('repository', 'commit', 'tag', 'approval-run-id'):
        check.add_argument('--' + name, required=True)
    check.add_argument('--manifest', type=Path, required=True)
    check.add_argument('--receipt', type=Path, required=True)
    for action in ('draft', 'publish'):
        draft = sub.add_parser(action)
        for name in ('repository', 'commit', 'tag', 'approval-run-id'):
            draft.add_argument('--' + name, required=True)
        draft.add_argument('--manifest', type=Path, required=True)
        draft.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'receipt':
        value = json.loads(args.receipt.read_text())
        verify_receipt(value, args.manifest, args.commit, args.tag, args.approval_run_id, args.repository)
        print(value['draft_release_id'])
        return
    github = GitHub(os.environ.get('GH_TOKEN', ''))
    if args.action in ('draft', 'publish'):
        receipt = json.loads(args.receipt.read_text())
        verify_receipt(receipt, args.manifest, args.commit, args.tag, args.approval_run_id, args.repository)
        if args.action == 'draft':
            check_draft(github, args.repository, receipt['draft_release_id'], args.manifest,
                        args.commit, args.tag, receipt)
            print('Existing unpublished draft and tag still match the approved identities and bytes.')
        else:
            print(json.dumps(publish(github, args.repository, receipt, args.manifest,
                                     args.commit, args.tag, args.approval_run_id)))
        return
    if args.action == 'environment':
        print(json.dumps(check_environment(github, args.repository)))
        return
    check_authorization(os.environ.get('COINLINE_RELEASE_AUTHORIZATION'), args.commit, args.manifest_sha256)
    check_environment(github, args.repository)
    _, assets = fetch(github, args.repository, args.draft_release_id, args.manifest_sha256, args.commit,
                      args.tag, args.namespace, args.output)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open('x') as output:
        json.dump({'approval_run_id': str(args.approval_run_id), 'source_commit': args.commit,
                   'release_tag': args.tag, 'manifest_sha256': args.manifest_sha256,
                   'draft_release_id': args.draft_release_id, 'repository': args.repository, 'assets': assets}, output, indent=2)
    print('Existing operator-approved bytes verified; no approval flags, registry images or release state changed.')


if __name__ == '__main__':
    main()
