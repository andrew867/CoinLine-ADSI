"""Source-linkage checks using an actual tiny BuildKit SLSA v1 statement."""
import copy
from contextlib import nullcontext
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from deploy import build_candidate, distribution, provenance


ROOT = Path(__file__).resolve().parents[1]
REVISION = 'd3646fa2ef128a1cdfa55e55e987a083756e2835'
PLATFORM_DIGEST = 'sha256:44a59b8e34e2b0e1977f43db4b94447ec8aa1ea55400c87b9556873347d7e260'
FIXTURE_REPOSITORY = 'https://example.invalid/provenance-fixture'


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.statement = json.loads((ROOT / 'tests/fixtures/provenance/buildkit-v1.json').read_text())[0]

    def test_actual_minimal_buildkit_statement_has_exact_source_and_subject(self):
        self.assertTrue(provenance.verify_statement(self.statement, PLATFORM_DIGEST, REVISION, FIXTURE_REPOSITORY))

    def test_wrong_candidate_revision_reproduced_in_live_control_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'source revision differs'):
            provenance.verify_statement(self.statement, PLATFORM_DIGEST, '0' * 40)

    def test_wrong_subject_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'subject does not match'):
            provenance.verify_statement(self.statement, 'sha256:' + '0' * 64, REVISION)

    def test_consistent_foreign_repository_is_refused(self):
        value = copy.deepcopy(self.statement)
        value['predicate']['runDetails']['metadata']['buildkit_metadata']['vcs']['source'] = 'https://example.invalid/foreign'
        value['predicate']['buildDefinition']['externalParameters']['request']['root']['request']['args']['vcs:source'] = 'https://example.invalid/foreign'
        with self.assertRaisesRegex(ValueError, 'repository') as failure:
            provenance.verify_statement(value, PLATFORM_DIGEST, REVISION, FIXTURE_REPOSITORY)
        self.assertEqual(failure.exception.code, 'source_repository_mismatch')
        self.assertFalse(failure.exception.diagnostic['metadata_repository_matches_expected'])
        self.assertNotIn('example.invalid',json.dumps(failure.exception.diagnostic))

    def test_refusal_diagnostics_do_not_expose_source_credentials_or_invalid_revisions(self):
        secret = 'https://credential-value@example.invalid/private'
        diagnostic = provenance.source_observation({'source':secret,'revision':'sensitive-value'},
            {'vcs:source':secret,'vcs:revision':REVISION+'-dirty'},REVISION,provenance.SOURCE_REPOSITORY)
        self.assertTrue(diagnostic['repository_records_consistent'])
        self.assertIsNone(diagnostic['metadata_revision'])
        self.assertEqual(diagnostic['request_revision'],REVISION+'-dirty')
        self.assertNotIn('credential-value',json.dumps(diagnostic))
        self.assertNotIn('sensitive-value',json.dumps(diagnostic))

    def test_buildx_dirty_revision_suffix_is_refused(self):
        value = copy.deepcopy(self.statement)
        value['predicate']['runDetails']['metadata']['buildkit_metadata']['vcs']['revision'] += '-dirty'
        value['predicate']['buildDefinition']['externalParameters']['request']['root']['request']['args']['vcs:revision'] += '-dirty'
        with self.assertRaisesRegex(ValueError, 'source revision'):
            provenance.verify_statement(value, PLATFORM_DIGEST, REVISION)

    def test_malformed_manifest_has_deliberate_refusal(self):
        component = {'repository':'127.0.0.1:5000/fixture','digest':PLATFORM_DIGEST,
                     'platforms':[{'digest':PLATFORM_DIGEST}],'revision':REVISION}
        for value in ([], {'manifests':[None]}, {'manifests':[{'annotations':[]}]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                provenance.collect(component, lambda ref: value)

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
                metadata['buildkit_metadata']['vcs']['revision'] += '-dirty'
                args['vcs:revision'] += '-dirty'
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                provenance.verify_statement(value, PLATFORM_DIGEST, REVISION, FIXTURE_REPOSITORY)

    def test_product_default_requires_the_project_repository(self):
        with self.assertRaisesRegex(ValueError, 'repository'):
            provenance.verify_statement(self.statement, PLATFORM_DIGEST, REVISION)
        value = copy.deepcopy(self.statement)
        value['predicate']['runDetails']['metadata']['buildkit_metadata']['vcs']['source'] = provenance.SOURCE_REPOSITORY
        value['predicate']['buildDefinition']['externalParameters']['request']['root']['request']['args']['vcs:source'] = provenance.SOURCE_REPOSITORY
        self.assertTrue(provenance.verify_statement(value, PLATFORM_DIGEST, REVISION))

    def test_clean_source_check_uses_actual_git_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            def git(*args):
                return subprocess.check_output(['git', *args],cwd=directory,stderr=subprocess.DEVNULL,timeout=10)
            git('init','--initial-branch=fixture')
            file = directory/'input.txt'
            file.write_text('clean\n')
            git('add','input.txt')
            git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','Fixture source')
            revision = git('rev-parse','HEAD').decode().strip()
            with patch.object(build_candidate,'ROOT',directory):
                build_candidate.require_clean_source(revision)
                file.write_text('changed\n')
                with self.assertRaisesRegex(ValueError,'dirty'):
                    build_candidate.require_clean_source(revision)
                file.write_text('clean\n')
                with self.assertRaisesRegex(ValueError,'checkout changed'):
                    build_candidate.require_clean_source('0'*40)

    def test_build_context_excludes_ignored_outputs_without_deleting_them(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            def git(*args):
                return subprocess.check_output(['git',*args],cwd=directory,stderr=subprocess.DEVNULL,timeout=10)
            git('init','--initial-branch=fixture')
            (directory/'.gitignore').write_text('/build/\n')
            (directory/'Dockerfile').write_text('FROM scratch\n')
            git('add','.gitignore','Dockerfile')
            git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','Fixture source')
            revision=git('rev-parse','HEAD').decode().strip()
            output=directory/'build'/'candidate'
            output.mkdir(parents=True)
            retained=output/'retained.json'
            retained.write_text('original evidence')
            self.assertEqual(git('status','--porcelain').strip(),b'')
            self.assertTrue(git('status','--porcelain','--ignored').strip())
            with patch.object(build_candidate,'ROOT',directory):
                with self.assertRaisesRegex(ValueError,'dirty'):
                    build_candidate.require_clean_source(revision,include_ignored=True)
                context=build_candidate.prepare_build_context(output,revision)
                build_candidate.require_clean_source(revision,context,include_ignored=True)
                self.assertEqual((context/'Dockerfile').read_text(),'FROM scratch\n')
                self.assertFalse((context/'build').exists())
                self.assertEqual(retained.read_text(),'original evidence')
                with self.assertRaisesRegex(ValueError,'retained'):
                    build_candidate.prepare_build_context(output,revision)

    def test_direct_export_refuses_public_destination_before_any_docker_command(self):
        with patch.object(build_candidate, 'command') as command:
            with self.assertRaisesRegex(ValueError, 'loopback registry'):
                build_candidate.push_build('fixture', 'ghcr.io/example/fixture:test', 'Dockerfile',
                                           REVISION, Path('metadata.json'))
        command.assert_not_called()

    def test_producer_uses_committed_context_for_builds_and_manifest_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            def git(*args):
                return subprocess.check_output(['git',*args],cwd=directory,stderr=subprocess.DEVNULL,timeout=10)
            git('init','--initial-branch=fixture')
            git('config','core.autocrlf','false')
            tracked={'.gitignore':'/build/\n', 'Dockerfile':'FROM scratch\n',
                     'compose.yaml':'services: {}\n', 'deploy/shadybank-contract.json':'{"fixture":true}\n',
                     'service/coinline_adsi/migrations/001.sql':'SELECT 1;\n'}
            for name,value in tracked.items():
                path=directory/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(value.encode())
            git('add','.')
            git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-m','Fixture source')
            revision=git('rev-parse','HEAD').decode().strip()
            output=directory/'build'/'candidate'
            output.mkdir(parents=True)
            (output/'retained.json').write_text('original evidence')
            def exported(builder,tag,dockerfile,commit,metadata,**options):
                context=options['context']
                self.assertEqual(commit,revision)
                self.assertEqual(Path(dockerfile),context/'Dockerfile')
                build_candidate.require_clean_source(revision,context,include_ignored=True)
                self.assertEqual((context/'Dockerfile').read_text(),tracked['Dockerfile'])
                (directory/'compose.yaml').write_text('changed caller input\n')
                (directory/'deploy/shadybank-contract.json').write_text('{"changed":true}\n')
                (directory/'service/coinline_adsi/migrations/001.sql').write_text('SELECT 2;\n')
                return '127.0.0.1:5000/fixture@'+PLATFORM_DIGEST
            original_command=build_candidate.command
            def command(*args,**options):
                if args[:2]==('docker','pull'):
                    return SimpleNamespace(stdout='')
                return original_command(*args,**options)
            with patch.object(build_candidate,'ROOT',directory), \
                    patch.object(build_candidate,'BUILD',{'app':('Dockerfile',None,())}), \
                    patch.object(build_candidate,'COMPOSE_FILES',{'compose.yaml'}), \
                    patch.object(build_candidate,'candidate_builder',return_value=nullcontext('fixture-builder')), \
                    patch.object(build_candidate,'command',side_effect=command), \
                    patch.object(build_candidate,'push_build',side_effect=exported), \
                    patch.object(build_candidate,'record',return_value={'revision':revision}), \
                    patch.object(build_candidate,'record_provenance'), \
                    patch.object(build_candidate,'inventory',return_value=[]), \
                    patch.object(sys,'argv',['build_candidate','--registry','127.0.0.1:5000/fixture',
                                            '--output',str(output/'candidate.json')]):
                build_candidate.main()
            candidate=json.loads((output/'candidate.json').read_text())
            self.assertEqual(candidate['source_commit'],revision)
            self.assertEqual(candidate['shadybank_contract'],{'fixture':True})
            self.assertEqual(candidate['compose']['files']['compose.yaml'],
                             hashlib.sha256(tracked['compose.yaml'].encode()).hexdigest())
            migration='001.sql:'+hashlib.sha256(tracked['service/coinline_adsi/migrations/001.sql'].encode()).hexdigest()
            self.assertEqual(candidate['compose']['schema_version'],'sha256:'+hashlib.sha256(migration.encode()).hexdigest())
            self.assertEqual((output/'retained.json').read_text(),'original evidence')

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

    def test_hosted_upload_selects_actual_producer_provenance_files(self):
        workflow=(ROOT/'.github/workflows/alpha-candidate.yml').read_text()
        upload=workflow.split('name: Record candidate evidence only',1)[1]
        patterns=[line.strip() for line in upload.split('path: |',1)[1].split('if-no-files-found:',1)[0].splitlines()
                  if line.strip()]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            output=root/'build/candidate'
            output.mkdir(parents=True)
            expected=set()
            with patch.object(build_candidate,'collect_provenance',return_value=[self.statement]):
                for role in ('app','gateway','postgres','reference','terminal'):
                    build_candidate.record_provenance({},output,role)
                    expected.add((output/(role+'.build-provenance.json')).resolve())
            private=output/'builder-report.json'
            private.write_text('{"private":"node details"}')
            selected={path.resolve() for pattern in patterns for path in root.glob(pattern) if path.is_file()}
            self.assertEqual(expected,selected)
            self.assertNotIn(private.resolve(),selected)

    def test_push_command_requires_direct_export_and_explicit_supported_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            metadata = Path(directory) / 'metadata.json'
            def exported(*args, **options):
                metadata.write_text(json.dumps({'containerimage.digest': PLATFORM_DIGEST}))
                return SimpleNamespace(stdout='')
            with patch.object(build_candidate, 'command', side_effect=exported) as command, \
                    patch.object(build_candidate, 'raw_manifest', return_value={}), \
                    patch.object(build_candidate, 'require_clean_source', create=True) as clean:
                build_candidate.push_build('fixture-builder', '127.0.0.1:5000/fixture:test',
                    'Dockerfile', REVISION, metadata, target='runtime', build_args=('FIXTURE=1',))
            args = command.call_args.args
            self.assertEqual(args[:4], ('docker', 'buildx', 'build', '--builder'))
            self.assertIn('--provenance=mode=min,version=v1', args)
            self.assertIn('type=image,name=127.0.0.1:5000/fixture:test,push=true,registry.insecure=true', args)
            self.assertNotIn('--load', args)
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.kwargs.get('env',{}).get('BUILDX_GIT_CHECK_DIRTY'), '1')
            self.assertEqual(command.call_args.kwargs.get('env',{}).get('BUILDX_GIT_INFO'), '1')
            self.assertGreater(command.call_args.kwargs.get('timeout',0), 0)
            self.assertLessEqual(command.call_args.kwargs['timeout'], 3600)
            self.assertEqual(clean.call_count, 2)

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
            public_path = Path(directory) / 'builder-public-report.json'
            self.assertTrue(public_path.exists())
            public = json.loads(public_path.read_text())
            self.assertNotIn('builder', public)
            self.assertNotIn('name', public)
            self.assertNotIn('owner', public)

    def test_public_builder_receipt_keeps_safe_refusal_and_actual_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            def command(*args, **options):
                if args[:3]==('docker','inspect','--format'):
                    if args[3]=='{{json .State}}':
                        return SimpleNamespace(stdout=json.dumps({'Running':False,'ExitCode':1,'OOMKilled':False,'FinishedAt':'observed'}))
                    return SimpleNamespace(stdout=json.dumps({'NanoCpus':1500000000,'Memory':2147483648,'MemorySwap':2147483648,
                        'NetworkMode':'host','LogConfig':{'Type':'json-file','Config':{'max-size':'1m','max-file':'2'}}}))
                return SimpleNamespace(stdout='private-node-details')
            def process(args, **options):
                if args[:3]==['docker','container','inspect']:
                    return SimpleNamespace(returncode=1,stdout='')
                if args[:2]==['docker','inspect']:
                    owner=json.loads((directory/'builder-report.json').read_text())['owner']
                    return SimpleNamespace(returncode=0,stdout=json.dumps([{'Id':'owned-id',
                        'Config':{'Labels':{'coinline.candidate.owner':owner}},'State':{'Running':True}}]))
                return SimpleNamespace(returncode=0,stdout='workers')
            error=provenance.EvidenceRefusal('private error text','source_revision_mismatch',{'metadata_revision_dirty':True})
            error.producer_component='app'
            error.producer_phase='provenance'
            with patch.object(build_candidate,'command',side_effect=command), \
                    patch.object(build_candidate.subprocess,'run',side_effect=process):
                with self.assertRaises(provenance.EvidenceRefusal):
                    with build_candidate.candidate_builder(directory,'127.0.0.1:5000/fixture'):
                        raise error
            public=json.loads((directory/'builder-public-report.json').read_text())
            self.assertEqual(public['refusal'],{'code':'source_revision_mismatch','component':'app','phase':'provenance',
                                               'evidence':{'metadata_revision_dirty':True}})
            self.assertFalse(public['cleanup']['Running'])
            self.assertEqual(public['cleanup']['ExitCode'],1)
            self.assertNotIn('private error text',json.dumps(public))
            self.assertNotIn('private-node-details',json.dumps(public))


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
        self.assertEqual(provenance.collect(component, distribution.raw_manifest, FIXTURE_REPOSITORY), [self.statement])
        with self.assertRaisesRegex(ValueError, 'repository'):
            distribution.attestations(component)
        component['revision'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'source revision differs'):
            provenance.collect(component, distribution.raw_manifest, FIXTURE_REPOSITORY)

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
            provenance.collect(component, distribution.raw_manifest, FIXTURE_REPOSITORY)


if __name__ == '__main__':
    unittest.main()
