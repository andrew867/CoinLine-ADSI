"""Verify attached BuildKit provenance subjects and source revisions.

These checks bind unsigned builder statements to retained bytes. They do not
authenticate a builder identity or grant a supply-chain assurance level.
"""
import hashlib
import http.client
import json
import re


PREDICATE = 'https://slsa.dev/provenance/v1'
SOURCE_REPOSITORY = 'https://github.com/andrew867/CoinLine-ADSI'


class EvidenceRefusal(ValueError):
    def __init__(self, message, code, diagnostic=None):
        super().__init__(message)
        self.code = code
        self.diagnostic = diagnostic or {}


def source_observation(vcs, args, revision, repository):
    vcs = vcs if isinstance(vcs, dict) else {}
    args = args if isinstance(args, dict) else {}
    def safe(value):
        return value if isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}(?:-dirty)?', value) else None
    source, requested = vcs.get('source'), args.get('vcs:source')
    return {'expected_revision':safe(revision), 'metadata_revision':safe(vcs.get('revision')),
            'request_revision':safe(args.get('vcs:revision')),
            'metadata_revision_dirty':isinstance(vcs.get('revision'),str) and vcs['revision'].endswith('-dirty'),
            'repository_records_consistent':isinstance(source,str) and source == requested,
            'metadata_repository_matches_expected':isinstance(source,str) and isinstance(repository,str) and
                source.removesuffix('.git') == repository.removesuffix('.git'),
            'request_repository_matches_expected':isinstance(requested,str) and isinstance(repository,str) and
                requested.removesuffix('.git') == repository.removesuffix('.git')}


def blob(repository, digest):
    host, name = repository.split('/', 1)
    if not host.startswith('127.0.0.1:'):
        raise ValueError('Provenance collector requires the private candidate registry.')
    connection = http.client.HTTPConnection(host, timeout=30)
    try:
        connection.request('GET', f'/v2/{name}/blobs/{digest}')
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Candidate attestation blob unavailable.')
        payload = response.read(16 * 1024 * 1024 + 1)
    finally:
        connection.close()
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError('Candidate attestation blob exceeds its byte bound.')
    if 'sha256:' + hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError('Candidate attestation blob hash differs.')
    return payload


def verify_statement(statement, target, revision, expected_repository=SOURCE_REPOSITORY):
    if not isinstance(statement, dict) or statement.get('predicateType') != PREDICATE:
        return False
    if statement.get('_type') != 'https://in-toto.io/Statement/v1':
        raise ValueError('Unsupported build provenance statement format.')
    subjects = statement.get('subject')
    if not isinstance(subjects, list) or not any(isinstance(item, dict) and
            isinstance(item.get('digest'), dict) and item['digest'].get('sha256') == target.removeprefix('sha256:')
            for item in subjects):
        raise ValueError('Provenance subject does not match the platform image.')
    try:
        predicate = statement['predicate']
        vcs = predicate['runDetails']['metadata']['buildkit_metadata']['vcs']
        request = predicate['buildDefinition']['externalParameters']['request']
        root_args = request['root']['request']['args']
    except (KeyError, TypeError):
        raise EvidenceRefusal('Build provenance has no supported source revision evidence.', 'source_evidence_missing') from None
    observation = source_observation(vcs, root_args, revision, expected_repository)
    if not isinstance(vcs, dict) or not isinstance(root_args, dict) or \
            re.fullmatch(r'[0-9a-f]{40}', str(revision)) is None or \
            vcs.get('revision') != revision or root_args.get('vcs:revision') != revision:
        raise EvidenceRefusal('Build provenance source revision differs from the candidate.', 'source_revision_mismatch', observation)
    if not isinstance(vcs.get('source'), str) or not vcs['source'] or \
            root_args.get('vcs:source') != vcs['source']:
        raise EvidenceRefusal('Build provenance source repository is missing or inconsistent.', 'source_repository_inconsistent', observation)
    if not isinstance(expected_repository, str) or \
            vcs['source'].removesuffix('.git') != expected_repository.removesuffix('.git'):
        raise EvidenceRefusal('Build provenance source repository differs from the expected repository.', 'source_repository_mismatch', observation)
    return True


def collect(component, raw_manifest, expected_repository=SOURCE_REPOSITORY):
    index = raw_manifest(component['repository'] + '@' + component['digest'])
    if not isinstance(index, dict) or not isinstance(index.get('manifests', []), list):
        raise ValueError('Malformed build provenance index.')
    statements = []
    platforms = {item['digest'] for item in component['platforms']}
    covered = set()
    for item in index.get('manifests', []):
        if not isinstance(item, dict) or not isinstance(item.get('annotations', {}), dict):
            raise ValueError('Malformed build provenance descriptor.')
        if item.get('annotations', {}).get('vnd.docker.reference.type') != 'attestation-manifest':
            continue
        target = item['annotations'].get('vnd.docker.reference.digest')
        if target not in platforms:
            raise ValueError('Attestation refers to an unexpected platform image.')
        if re.fullmatch(r'sha256:[0-9a-f]{64}', str(item.get('digest'))) is None:
            raise ValueError('Malformed build provenance manifest digest.')
        manifest = raw_manifest(component['repository'] + '@' + item['digest'])
        if not isinstance(manifest, dict) or not isinstance(manifest.get('layers'), list):
            raise ValueError('Malformed build provenance manifest.')
        for layer in manifest['layers']:
            if not isinstance(layer, dict):
                raise ValueError('Malformed build provenance layer.')
            if not isinstance(layer.get('mediaType'), str):
                raise ValueError('Malformed build provenance layer media type.')
            if layer['mediaType'] != 'application/vnd.in-toto+json':
                continue
            if re.fullmatch(r'sha256:[0-9a-f]{64}', str(layer.get('digest'))) is None:
                raise ValueError('Malformed build provenance blob digest.')
            statement = json.loads(blob(component['repository'], layer['digest']))
            if verify_statement(statement, target, component.get('revision'), expected_repository):
                statements.append(statement)
                covered.add(target)
    if statements and covered != platforms:
        raise ValueError('Build provenance does not cover every candidate platform.')
    return statements
