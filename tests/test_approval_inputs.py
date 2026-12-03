"""Real loopback HTTP contract checks using synthetic approval documents only."""
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import httpx

from deploy import approval_inputs, stage_approved, validate_release
import test_release_validation as release_fixture
from test_release_validation import ROOT


class ApprovalInputTests(unittest.TestCase):
    def setUp(self):
        release_fixture.ReleaseValidationTests.setUp(self)
        release_fixture.ReleaseValidationTests.write(self)
        self.files = {path.name: path.read_bytes() for path in self.root.iterdir() if path.is_file()}
        self.assets = [{'id': index, 'name': name, 'size': len(data), 'state': 'uploaded',
                        'digest': 'sha256:' + hashlib.sha256(data).hexdigest(), 'download_count': 0}
                       for index, (name, data) in enumerate(self.files.items(), 1)]
        self.draft = {'id': 1, 'draft': True, 'prerelease': True, 'tag_name': self.document['release_tag'],
                      'target_commitish': self.commit, 'assets': self.assets}
        self.receipt = {'approval_run_id': '123', 'source_commit': self.commit,
                        'release_tag': self.document['release_tag'],
                        'manifest_sha256': hashlib.sha256(self.files['coinline-release.json']).hexdigest(),
                        'draft_release_id': 1, 'repository': 'example/fixture',
                        'assets': {asset['name']: {key: asset[key] for key in ('id', 'name', 'size', 'state', 'digest')}
                                   for asset in self.assets}}
        self.tag_ref = {'ref': 'refs/tags/' + self.document['release_tag'],
                        'object': {'type': 'commit', 'sha': self.commit}}
        self.annotated_tags = {}
        self.patches = []
        self.bad_publish_response = False
        self.change_after_publish = False
        self.calls = []
        self.actual_bytes = {}
        self.redirect = None
        self.metadata_reads = 0
        self.change_on_second_metadata = False
        self.environment_missing = False
        self.environment_status = 200
        self.environment = {'name': 'alpha-release', 'protection_rules': [
            {'type': 'required_reviewers', 'reviewers': [{'type': 'User', 'reviewer': {'id': 17}}]}]}
        self.redirected_authorization = 'not observed'
        self.redirect_payload = b'synthetic approved storage payload'
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                fixture.calls.append(self.path)
                if self.path == '/redirected-binary':
                    fixture.redirected_authorization = self.headers.get('Authorization')
                    self.send_response(200)
                    self.send_header('Content-Length', str(len(fixture.redirect_payload)))
                    self.end_headers()
                    self.wfile.write(fixture.redirect_payload)
                    return
                if self.headers.get('Authorization') != 'Bearer synthetic-approval-token':
                    self.send_error(401)
                    return
                if self.path == '/repos/example/fixture/environments/alpha-release' and not fixture.environment_missing:
                    if fixture.environment_status != 200:
                        self.send_error(fixture.environment_status)
                        return
                    body = json.dumps(fixture.environment).encode()
                elif self.path == '/repos/example/fixture/releases/1':
                    fixture.metadata_reads += 1
                    if fixture.change_on_second_metadata and fixture.metadata_reads == 2:
                        fixture.draft['target_commitish'] = 'e' * 40
                    if fixture.change_after_publish and fixture.patches:
                        fixture.assets[0]['id'] += 1000
                    body = json.dumps(fixture.draft).encode()
                elif self.path == '/repos/example/fixture/git/ref/tags/' + fixture.document['release_tag']:
                    body = json.dumps(fixture.tag_ref).encode()
                elif self.path.startswith('/repos/example/fixture/git/tags/'):
                    value = fixture.annotated_tags.get(self.path.rsplit('/', 1)[1])
                    if value is None:
                        self.send_error(404)
                        return
                    body = json.dumps(value).encode()
                elif self.path.startswith('/repos/example/fixture/releases/assets/'):
                    index = int(self.path.rsplit('/', 1)[1])
                    asset = next(item for item in fixture.assets if item['id'] == index)
                    if fixture.redirect:
                        self.send_response(302)
                        self.send_header('Location', fixture.redirect)
                        self.end_headers()
                        return
                    body = fixture.actual_bytes.get(asset['name'], fixture.files[asset['name']])
                    asset['download_count'] += 1
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_PATCH(self):
                if self.path != '/repos/example/fixture/releases/1' or \
                        self.headers.get('Authorization') != 'Bearer synthetic-approval-token':
                    self.send_error(403)
                    return
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 1024:
                    self.send_error(400)
                    return
                value = json.loads(self.rfile.read(size))
                fixture.patches.append(value)
                fixture.draft.update(draft=value['draft'], prerelease=value['prerelease'])
                result = copy.deepcopy(fixture.draft)
                if fixture.bad_publish_response:
                    result['id'] = 2
                body = json.dumps(result).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.client = httpx.Client(base_url=f'http://127.0.0.1:{self.server.server_port}', trust_env=False,
                                   follow_redirects=False, timeout=5)
        self.addCleanup(self.client.close)
        self.github = approval_inputs.GitHub('synthetic-approval-token', self.client)
        self.manifest_sha = hashlib.sha256(self.files['coinline-release.json']).hexdigest()

    def fetch(self, **changes):
        args = dict(github=self.github, repository='example/fixture', release_id=1,
                    manifest_sha=self.manifest_sha, commit=self.commit, tag=self.document['release_tag'],
                    namespace=self.namespace, output=self.root / 'downloaded', root=ROOT)
        args.update(changes)
        return approval_inputs.fetch(**args)

    def test_real_http_exact_inputs_and_existing_validator(self):
        result = self.fetch()
        self.assertEqual(result, (self.document, self.receipt['assets']))
        for name, expected in self.files.items():
            self.assertEqual((self.root / 'downloaded' / name).read_bytes(), expected)
        self.assertEqual(self.metadata_reads, 2)
        self.assertEqual(self.review['distribution_approved'], True)

    def test_missing_exact_operator_authorization(self):
        for value in ('', None, f'approve:{"f" * 40}:{self.manifest_sha}'):
            with self.assertRaisesRegex(ValueError, 'authorization'):
                approval_inputs.check_authorization(value, self.commit, self.manifest_sha)
        approval_inputs.check_authorization(f'approve:{self.commit}:{self.manifest_sha}', self.commit, self.manifest_sha)
        self.assertEqual(self.calls, [])

    def test_wrong_hash_refused_before_manifest_download(self):
        with self.assertRaisesRegex(ValueError, 'metadata differs'):
            self.fetch(manifest_sha='0' * 64)
        self.assertEqual(self.calls, ['/repos/example/fixture/git/ref/tags/' + self.document['release_tag'],
                                      '/repos/example/fixture/releases/1'])

    def test_changed_actual_bytes_refused(self):
        self.actual_bytes['coinline-release.json'] = b'x' * len(self.files['coinline-release.json'])
        with self.assertRaisesRegex(ValueError, 'content differs'):
            self.fetch()

    def test_wrong_source_and_published_release_refused(self):
        for field, value in (('target_commitish', 'f' * 40), ('draft', False), ('tag_name', 'v9.9.9-alpha.9')):
            changed = copy.deepcopy(self.draft)
            changed[field] = value
            with self.assertRaisesRegex(ValueError, 'source, tag or state'):
                approval_inputs.draft_inventory(changed, self.commit, self.document['release_tag'])

    def test_draft_api_identity_must_match_requested_id(self):
        self.draft['id'] = 2
        with self.assertRaisesRegex(ValueError, 'Draft release ID differs'):
            self.fetch()
        self.assertEqual(self.calls, ['/repos/example/fixture/git/ref/tags/' + self.document['release_tag'],
                                      '/repos/example/fixture/releases/1'])

    def test_unlisted_and_unsafe_assets_refused(self):
        extra = {'id': 1000, 'name': 'unexpected.txt', 'state': 'uploaded', 'size': 1, 'digest': 'sha256:' + '0' * 64}
        self.assets.append(extra)
        with self.assertRaisesRegex(ValueError, 'missing or unlisted'):
            self.fetch()
        extra['name'] = '../escape'
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            approval_inputs.draft_inventory(self.draft, self.commit, self.document['release_tag'])

    def test_unresolved_distribution_is_not_approved_by_fetch(self):
        review = json.loads(self.files['review.json'])
        review['distribution_approved'] = False
        review['unresolved'] = ['Synthetic unresolved decision']
        self.files['review.json'] = json.dumps(review).encode()
        document = copy.deepcopy(self.document)
        document['supply_chain']['review_report']['sha256'] = hashlib.sha256(self.files['review.json']).hexdigest()
        self.files['coinline-release.json'] = json.dumps(document).encode()
        self.manifest_sha = hashlib.sha256(self.files['coinline-release.json']).hexdigest()
        for asset in self.assets:
            asset.update(size=len(self.files[asset['name']]), digest='sha256:' + hashlib.sha256(self.files[asset['name']]).hexdigest())
        with self.assertRaisesRegex(ValueError, 'Distribution review'):
            self.fetch()
        self.assertFalse(json.loads((self.root / 'downloaded/review.json').read_text())['distribution_approved'])

    def test_draft_change_during_download_is_refused(self):
        self.change_on_second_metadata = True
        with self.assertRaisesRegex(ValueError, 'source, tag or state'):
            self.fetch()

    def test_redirect_cannot_receive_authorization(self):
        self.redirect = 'https://example.invalid/credential-target'
        with self.assertRaisesRegex(ValueError, 'Unapproved asset redirect'):
            self.fetch()
        self.assertEqual(len(self.calls), 3)

    def test_supported_storage_redirect_strips_token_on_actual_http(self):
        fixture = self
        routed = []

        class LoopbackStorageRoute(httpx.BaseTransport):
            """Route the storage hostname to this HTTP fixture; leave headers intact."""
            def __init__(self):
                self.network = httpx.HTTPTransport(trust_env=False)

            def handle_request(self, request):
                if request.url.host == 'release-assets.githubusercontent.com':
                    routed.append(str(request.url))
                    endpoint = request.url.copy_with(scheme='http', host='127.0.0.1',
                                                     port=fixture.server.server_port, path='/redirected-binary')
                    request = httpx.Request(request.method, endpoint, headers=request.headers,
                                            stream=request.stream, extensions=request.extensions)
                return self.network.handle_request(request)

            def close(self):
                self.network.close()

        self.redirect = 'https://release-assets.githubusercontent.com/approved.bin'
        with httpx.Client(base_url=f'http://127.0.0.1:{self.server.server_port}',
                          transport=LoopbackStorageRoute(), follow_redirects=False, timeout=5) as client:
            github = approval_inputs.GitHub('synthetic-approval-token', client)
            target = self.root / 'redirected.bin'
            github.download('/repos/example/fixture/releases/assets/1', target,
                            hashlib.sha256(self.redirect_payload).hexdigest(), len(self.redirect_payload), time.monotonic() + 10)
        self.assertEqual(target.read_bytes(), self.redirect_payload)
        self.assertEqual(routed, [self.redirect])
        self.assertIsNone(self.redirected_authorization)

    def test_approval_receipt_cannot_change_source_or_run(self):
        receipt = self.receipt
        approval_inputs.verify_receipt(receipt, self.manifest, self.commit, self.document['release_tag'], '123', 'example/fixture')
        with self.assertRaisesRegex(ValueError, 'authority run'):
            approval_inputs.verify_receipt(receipt, self.manifest, self.commit, self.document['release_tag'], '124', 'example/fixture')
        with self.assertRaisesRegex(ValueError, 'authority run'):
            approval_inputs.verify_receipt(receipt, self.manifest, self.commit, self.document['release_tag'], '123', 'other/fixture')
        del receipt['assets']
        with self.assertRaisesRegex(ValueError, 'asset identities'):
            approval_inputs.verify_receipt(receipt, self.manifest, self.commit, self.document['release_tag'], '123', 'example/fixture')

    def test_conflicting_asset_hashes_refused(self):
        changed = copy.deepcopy(self.document)
        changed['supply_chain']['notices'] = {'name': 'fixture.json', 'sha256': '0' * 64}
        with self.assertRaisesRegex(ValueError, 'Conflicting release asset'):
            validate_release.asset_inventory(changed)

    def test_environment_must_already_exist_and_be_readable(self):
        self.environment_missing = True
        with self.assertRaises(httpx.HTTPStatusError):
            approval_inputs.check_environment(self.github, 'example/fixture')
        self.assertEqual(self.calls, ['/repos/example/fixture/environments/alpha-release'])

    def test_environment_without_required_reviewers_is_refused(self):
        for rules in ([], None, {}, [{'type': 'wait_timer', 'wait_timer': 30}]):
            with self.subTest(rules=rules):
                self.environment['protection_rules'] = rules
                with self.assertRaisesRegex(ValueError, 'reviewer|protection'):
                    approval_inputs.check_environment(self.github, 'example/fixture')
        del self.environment['protection_rules']
        with self.assertRaisesRegex(ValueError, 'reviewer|protection'):
            approval_inputs.check_environment(self.github, 'example/fixture')

    def test_environment_malformed_reviewers_are_refused(self):
        for reviewers in (None, [], {}, [None], [{'type': 'User'}],
                          [{'type': 'Other', 'reviewer': {'id': 17}}],
                          [{'type': 'User', 'reviewer': {'id': True}}],
                          [{'type': 'Team', 'reviewer': {'id': 0}}]):
            with self.subTest(reviewers=reviewers):
                self.environment['protection_rules'] = [{'type': 'required_reviewers', 'reviewers': reviewers}]
                with self.assertRaisesRegex(ValueError, 'reviewer'):
                    approval_inputs.check_environment(self.github, 'example/fixture')
        for value in (None, [], {'name': 'other', 'protection_rules': []},
                      {'name': 'alpha-release', 'protection_rules': [None]}):
            self.environment = value
            with self.assertRaisesRegex(ValueError, 'environment|protection'):
                approval_inputs.check_environment(self.github, 'example/fixture')

    def test_environment_http_failure_is_not_a_configuration_pass(self):
        for status in (403, 404, 500):
            with self.subTest(status=status):
                self.environment_status = status
                with self.assertRaises(httpx.HTTPStatusError):
                    approval_inputs.check_environment(self.github, 'example/fixture')

    def test_environment_accepts_configured_user_or_team_without_choosing_policy(self):
        for kind in ('User', 'Team'):
            self.environment['protection_rules'][0]['reviewers'][0]['type'] = kind
            result = approval_inputs.check_environment(self.github, 'example/fixture')
            self.assertEqual(result['required_reviewer_count'], 1)
            self.assertNotIn('prevent_self_review', result)

    def test_both_workflows_precheck_before_binding_environment(self):
        for name, protected in (('approve-alpha.yml', 'approve'), ('release.yml', 'release')):
            workflow = (ROOT / '.github/workflows' / name).read_text()
            jobs = dict(re.findall(r'^  ([a-z_]+):\n(.*?)(?=^  [a-z_]+:|\Z)',
                                   workflow.split('jobs:\n', 1)[1], re.M | re.S))
            self.assertIn('environment', jobs)
            self.assertNotIn('    environment:', jobs['environment'])
            self.assertIn('approval_inputs.py environment', jobs['environment'])
            self.assertIn('    needs: environment\n', jobs[protected])
            self.assertIn('    environment: alpha-release\n', jobs[protected])
        script = (ROOT / 'deploy/release.sh').read_text()
        self.assertLess(script.index('approval_inputs.py environment'), script.index('docker login'))

    def test_fetch_command_refuses_unprotected_environment_before_downloading(self):
        self.environment['protection_rules'] = []
        receipt = self.root / 'approval-receipt.json'
        options = ['approval_inputs', 'fetch', '--repository', 'example/fixture', '--draft-release-id', '1',
                   '--manifest-sha256', self.manifest_sha, '--commit', self.commit,
                   '--tag', self.document['release_tag'], '--namespace', self.namespace,
                   '--output', str(self.root / 'downloaded'), '--receipt', str(receipt), '--approval-run-id', '123']
        with patch.object(sys, 'argv', options), patch.object(approval_inputs, 'GitHub', return_value=self.github), \
                patch.dict(os.environ, {'GH_TOKEN': 'synthetic-approval-token',
                                       'COINLINE_RELEASE_AUTHORIZATION': f'approve:{self.commit}:{self.manifest_sha}'}):
            with self.assertRaisesRegex(ValueError, 'required reviewers'):
                approval_inputs.main()
        self.assertEqual(self.calls, ['/repos/example/fixture/environments/alpha-release'])
        self.assertFalse(receipt.exists())
        self.assertFalse((self.root / 'downloaded').exists())

    def test_actual_fetch_command_and_receipt_command(self):
        receipt = self.root / 'approval-receipt.json'
        options = ['approval_inputs', 'fetch', '--repository', 'example/fixture', '--draft-release-id', '1',
                   '--manifest-sha256', self.manifest_sha, '--commit', self.commit,
                   '--tag', self.document['release_tag'], '--namespace', self.namespace,
                   '--output', str(self.root / 'downloaded'), '--receipt', str(receipt), '--approval-run-id', '123']
        with patch.object(sys, 'argv', options), patch.object(approval_inputs, 'GitHub', return_value=self.github), \
                patch.dict(os.environ, {'GH_TOKEN': 'synthetic-approval-token',
                                       'COINLINE_RELEASE_AUTHORIZATION': f'approve:{self.commit}:{self.manifest_sha}'}):
            approval_inputs.main()
        value = json.loads(receipt.read_text())
        self.assertEqual(value['draft_release_id'], 1)
        self.assertEqual(value['manifest_sha256'], self.manifest_sha)
        self.assertEqual(value['assets'], self.receipt['assets'])
        approval_inputs.verify_receipt(value, self.root / 'downloaded/coinline-release.json',
                                       self.commit, self.document['release_tag'], '123', 'example/fixture')
        options = ['approval_inputs', 'receipt', '--repository', 'example/fixture',
                   '--manifest', str(self.root / 'downloaded/coinline-release.json'), '--receipt', str(receipt),
                   '--commit', self.commit, '--tag', self.document['release_tag'], '--approval-run-id', '123']
        with patch.object(sys, 'argv', options):
            approval_inputs.main()
        self.assertEqual(self.calls[0], '/repos/example/fixture/environments/alpha-release')

    def test_upstream_postgres_is_refused_before_staging(self):
        with self.assertRaisesRegex(ValueError, 'upstream images'):
            stage_approved.publication_targets(self.document, self.namespace)
        project = copy.deepcopy(self.document)
        project['components']['postgres']['repository'] = self.namespace + '/postgres'
        stage_approved.publication_targets(project, self.namespace)

    def test_retained_candidate_cannot_change_source_or_images(self):
        candidate = {'source_commit': self.commit, 'source_bundle': self.document['compose']['source_bundle'],
                     'components': copy.deepcopy(self.document['components'])}
        stage_approved.bind_candidate(candidate, self.document)
        candidate['source_commit'] = 'e' * 40
        with self.assertRaisesRegex(ValueError, 'source or component set'):
            stage_approved.bind_candidate(candidate, self.document)
        candidate['source_commit'] = self.commit
        candidate['components']['app']['digest'] = 'sha256:' + 'e' * 64
        with self.assertRaisesRegex(ValueError, 'image identity'):
            stage_approved.bind_candidate(candidate, self.document)

    def test_draft_still_has_exact_approved_asset_metadata(self):
        approval_inputs.check_draft(self.github, 'example/fixture', 1, self.manifest,
                                    self.commit, self.document['release_tag'], self.receipt)
        self.assets[0]['digest'] = 'sha256:' + 'e' * 64
        with self.assertRaisesRegex(ValueError, 'changed after approval'):
            approval_inputs.check_draft(self.github, 'example/fixture', 1, self.manifest,
                                        self.commit, self.document['release_tag'], self.receipt)

    def test_recreated_asset_with_identical_bytes_is_refused(self):
        self.assets[0]['id'] += 1000
        with self.assertRaisesRegex(ValueError, 'identities changed'):
            approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                    self.commit, self.document['release_tag'], '123')
        self.assertEqual(self.patches, [])

    def test_live_tag_must_resolve_to_approved_commit(self):
        for target in ({'type': 'commit', 'sha': 'e' * 40}, {'type': 'tree', 'sha': self.commit}):
            self.tag_ref['object'] = target
            with self.assertRaisesRegex(ValueError, 'Release tag'):
                approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                        self.commit, self.document['release_tag'], '123')
        self.assertEqual(self.patches, [])

    def test_annotated_tag_and_nesting_bound(self):
        tag_sha = 'd' * 40
        self.tag_ref['object'] = {'type': 'tag', 'sha': tag_sha}
        self.annotated_tags[tag_sha] = {'sha': tag_sha, 'object': {'type': 'commit', 'sha': self.commit}}
        approval_inputs.check_tag(self.github, 'example/fixture', self.commit, self.document['release_tag'])
        self.annotated_tags[tag_sha]['object'] = {'type': 'tag', 'sha': tag_sha}
        with self.assertRaisesRegex(ValueError, 'nesting'):
            approval_inputs.check_tag(self.github, 'example/fixture', self.commit, self.document['release_tag'])

    def test_actual_publish_command_rechecks_same_release_after_patch(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'approval-receipt.json'
        path.write_text(json.dumps(self.receipt))
        options = ['approval_inputs', 'publish', '--repository', 'example/fixture',
                   '--manifest', str(self.manifest), '--receipt', str(path), '--commit', self.commit,
                   '--tag', self.document['release_tag'], '--approval-run-id', '123']
        with patch.object(sys, 'argv', options), patch.object(approval_inputs, 'GitHub', return_value=self.github):
            approval_inputs.main()
        self.assertEqual(self.patches, [{'draft': False, 'prerelease': True, 'make_latest': 'false'}])
        self.assertEqual(self.metadata_reads, 2)
        self.assertFalse(self.draft['draft'])
        self.assertEqual(self.calls[-2:], ['/repos/example/fixture/releases/1',
                                         '/repos/example/fixture/git/ref/tags/' + self.document['release_tag']])

    def test_publish_unlisted_approved_directory_file_is_refused(self):
        (self.root / 'unlisted.txt').write_text('synthetic unapproved file')
        with self.assertRaisesRegex(ValueError, 'unlisted files'):
            approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                    self.commit, self.document['release_tag'], '123')
        self.assertEqual(self.patches, [])

    def test_publish_response_and_separate_get_mismatch_are_not_success(self):
        self.bad_publish_response = True
        with self.assertRaisesRegex(ValueError, 'Publication response differs'):
            approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                    self.commit, self.document['release_tag'], '123')
        self.assertEqual(len(self.patches), 1)
        self.bad_publish_response = False
        self.draft['draft'] = True
        self.change_after_publish = True
        self.patches.clear()
        with self.assertRaisesRegex(ValueError, 'identities changed'):
            approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                    self.commit, self.document['release_tag'], '123')
        self.assertEqual(len(self.patches), 1)

    def test_publish_with_unprotected_environment_makes_no_patch(self):
        self.environment['protection_rules'] = []
        with self.assertRaisesRegex(ValueError, 'required reviewers'):
            approval_inputs.publish(self.github, 'example/fixture', self.receipt, self.manifest,
                                    self.commit, self.document['release_tag'], '123')
        self.assertEqual(self.patches, [])


if __name__ == '__main__':
    unittest.main()
