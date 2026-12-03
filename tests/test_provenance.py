"""Source-linkage checks using an actual tiny BuildKit SLSA v1 statement."""
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from deploy import build_candidate, distribution, provenance


ROOT = Path(__file__).resolve().parents[1]
REVISION = 'd3646fa2ef128a1cdfa55e55e987a083756e2835'
PLATFORM_DIGEST = 'sha256:44a59b8e34e2b0e1977f43db4b94447ec8aa1ea55400c87b9556873347d7e260'


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.statement = json.loads((ROOT / 'tests/fixtures/provenance/buildkit-v1.json').read_text())[0]

    def test_actual_minimal_buildkit_statement_has_exact_source_and_subject(self):
        self.assertTrue(provenance.verify_statement(self.statement, PLATFORM_DIGEST, REVISION))

    def test_wrong_candidate_revision_reproduced_in_live_control_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'source revision differs'):
            provenance.verify_statement(self.statement, PLATFORM_DIGEST, '0' * 40)

    def test_wrong_subject_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'subject does not match'):
            provenance.verify_statement(self.statement, 'sha256:' + '0' * 64, REVISION)

    def test_sbom_or_unknown_predicate_cannot_substitute_for_build_provenance(self):
        for predicate in ('https://spdx.dev/Document', 'https://example.invalid/unknown', None):
            self.statement['predicateType'] = predicate
            self.assertFalse(provenance.verify_statement(self.statement, PLATFORM_DIGEST, REVISION))

    def test_absent_conflicting_or_dirty_vcs_evidence_is_refused(self):
        for kind in ('missing', 'conflicting', 'dirty', 'repository'):
            value = copy.deepcopy(self.statement)
            metadata = value['predicate']['runDetails']['metadata']
            args = value['predicate']['buildDefinition']['externalParameters']['request']['root']['request']['args']
            if kind == 'missing':
                del metadata['buildkit_metadata']
            elif kind == 'conflicting':
                args['vcs:revision'] = '0' * 40
            elif kind == 'repository':
                args['vcs:source'] = 'https://example.invalid/other'
            else:
                metadata['buildkit_metadata']['vcs']['dirty'] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                provenance.verify_statement(value, PLATFORM_DIGEST, REVISION)

    def test_direct_export_refuses_public_destination_before_any_docker_command(self):
        with patch.object(build_candidate, 'command') as command:
            with self.assertRaisesRegex(ValueError, 'loopback registry'):
                build_candidate.push_build('fixture', 'ghcr.io/example/fixture:test', 'Dockerfile',
                                           REVISION, Path('metadata.json'))
        command.assert_not_called()

    def test_export_metadata_is_root_identity_not_local_store_id(self):
        with tempfile.TemporaryDirectory() as directory:
            metadata = Path(directory) / 'metadata.json'
            metadata.write_text(json.dumps({'containerimage.digest': PLATFORM_DIGEST}))
            with patch.object(build_candidate, 'raw_manifest', return_value={}) as verify:
                result = build_candidate.repository_digest('127.0.0.1:5000/fixture:test', metadata)
            self.assertEqual(result, '127.0.0.1:5000/fixture@' + PLATFORM_DIGEST)
            verify.assert_called_once_with(result)
            metadata.write_text(json.dumps({'containerimage.config.digest': PLATFORM_DIGEST}))
            with self.assertRaisesRegex(ValueError, 'registry root digest'):
                build_candidate.repository_digest('127.0.0.1:5000/fixture:test', metadata)

    def test_push_command_requires_direct_export_and_explicit_supported_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            metadata = Path(directory) / 'metadata.json'
            def exported(*args, **options):
                metadata.write_text(json.dumps({'containerimage.digest': PLATFORM_DIGEST}))
                return SimpleNamespace(stdout='')
            with patch.object(build_candidate, 'command', side_effect=exported) as command, \
                    patch.object(build_candidate, 'raw_manifest', return_value={}):
                build_candidate.push_build('fixture-builder', '127.0.0.1:5000/fixture:test',
                    'Dockerfile', REVISION, metadata, target='runtime', build_args=('FIXTURE=1',))
            args = command.call_args.args
            self.assertEqual(args[:4], ('docker', 'buildx', 'build', '--builder'))
            self.assertIn('--provenance=mode=min,version=v1', args)
            self.assertIn('type=image,name=127.0.0.1:5000/fixture:test,push=true,registry.insecure=true', args)
            self.assertNotIn('--load', args)
            self.assertEqual(command.call_count, 1)

    def test_builder_cleanup_refuses_foreign_ownership(self):
        with tempfile.TemporaryDirectory() as directory:
            def command(*args, **options):
                if args[:3] == ('docker', 'inspect', '--format'):
                    return SimpleNamespace(stdout=json.dumps({'NanoCpus': 1500000000, 'Memory': 2 * 1024**3,
                        'MemorySwap': 2 * 1024**3, 'NetworkMode': 'host',
                        'LogConfig': {'Type': 'json-file', 'Config': {'max-size': '1m', 'max-file': '2'}}}))
                return SimpleNamespace(stdout='synthetic builder')
            def process(args, **options):
                if args[:3] == ['docker', 'container', 'inspect']:
                    return SimpleNamespace(returncode=1, stdout='')
                if args[:2] == ['docker', 'inspect']:
                    return SimpleNamespace(returncode=0, stdout=json.dumps([{'Id': 'foreign-id',
                        'Config': {'Labels': {'coinline.candidate.owner': 'foreign'}}, 'State': {'Running': True}}]))
                return SimpleNamespace(returncode=0, stdout='workers')
            with patch.object(build_candidate, 'command', side_effect=command) as calls, \
                    patch.object(build_candidate.subprocess, 'run', side_effect=process):
                with self.assertRaisesRegex(ValueError, 'different ownership'):
                    with build_candidate.candidate_builder(Path(directory), '127.0.0.1:5000/fixture'):
                        pass
            self.assertFalse(any(call.args[:2] == ('docker', 'stop') for call in calls.call_args_list))
            report = json.loads((Path(directory) / 'builder-report.json').read_text())
            self.assertEqual(report['cleanup_error_type'], 'ValueError')


class RegistryCollectionTests(unittest.TestCase):
    """Actual bounded loopback registry reads, not a Docker build qualification."""
    def setUp(self):
        self.statement = json.loads((ROOT / 'tests/fixtures/provenance/buildkit-v1.json').read_text())[0]
        self.bodies = {}
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                body = fixture.bodies.get(self.path)
                if body is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def graph(self, statement=None):
        repository = f'127.0.0.1:{self.server.server_port}/fixture'
        payload = json.dumps(statement if statement is not None else self.statement).encode()
        digest = 'sha256:' + hashlib.sha256(payload).hexdigest()
        self.bodies['/v2/fixture/blobs/' + digest] = payload
        manifest = json.dumps({'layers': [{'mediaType': 'application/vnd.in-toto+json', 'digest': digest}]}).encode()
        manifest_digest = 'sha256:' + hashlib.sha256(manifest).hexdigest()
        self.bodies['/v2/fixture/manifests/' + manifest_digest] = manifest
        root = json.dumps({'schemaVersion': 2, 'manifests': [
            {'digest': PLATFORM_DIGEST, 'platform': {'os': 'linux', 'architecture': 'amd64'}},
            {'digest': manifest_digest, 'annotations': {'vnd.docker.reference.type': 'attestation-manifest',
                                                      'vnd.docker.reference.digest': PLATFORM_DIGEST}}]}).encode()
        root_digest = 'sha256:' + hashlib.sha256(root).hexdigest()
        self.bodies['/v2/fixture/manifests/' + root_digest] = root
        return {'repository': repository, 'digest': root_digest, 'revision': REVISION,
                'platforms': [{'os': 'linux', 'architecture': 'amd64', 'digest': PLATFORM_DIGEST}]}

    def test_actual_registry_reads_accept_exact_statement_and_refuse_wrong_revision(self):
        component = self.graph()
        self.assertEqual(distribution.attestations(component), [self.statement])
        component['revision'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'source revision differs'):
            distribution.attestations(component)

    def test_actual_registry_reads_refuse_changed_blob_bytes(self):
        component = self.graph()
        for name in self.bodies:
            if '/blobs/' in name:
                self.bodies[name] = b'changed authenticated bytes'
        with self.assertRaisesRegex(ValueError, 'blob hash differs'):
            distribution.attestations(component)

    def test_actual_sbom_only_graph_does_not_count_as_provenance(self):
        statement = copy.deepcopy(self.statement)
        statement['predicateType'] = 'https://spdx.dev/Document'
        self.assertEqual(distribution.attestations(self.graph(statement)), [])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'no source-linked build provenance'):
                build_candidate.record_provenance(self.graph(statement), Path(directory), 'fixture')
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_missing_platform_coverage_is_refused(self):
        component = self.graph()
        component['platforms'].append({'os': 'linux', 'architecture': 'arm64', 'digest': 'sha256:' + '0' * 64})
        with self.assertRaisesRegex(ValueError, 'cover every'):
            distribution.attestations(component)


if __name__ == '__main__':
    unittest.main()
