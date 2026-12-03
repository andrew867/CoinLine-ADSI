"""Verify attached BuildKit provenance subjects and source revisions.

These checks bind unsigned builder statements to retained bytes. They do not
authenticate a builder identity or grant a supply-chain assurance level.
"""
import hashlib
import http.client
import json
import re


PREDICATE = 'https://slsa.dev/provenance/v1'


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
        payload = response.read(16 * 1024 * 1024)
    finally:
        connection.close()
    if 'sha256:' + hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError('Candidate attestation blob hash differs.')
    return payload


def verify_statement(statement, target, revision):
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
        raise ValueError('Build provenance has no supported source revision evidence.') from None
    if not isinstance(vcs, dict) or not isinstance(root_args, dict) or \
            re.fullmatch(r'[0-9a-f]{40}', str(revision)) is None or \
            vcs.get('revision') != revision or root_args.get('vcs:revision') != revision:
        raise ValueError('Build provenance source revision differs from the candidate.')
    if not isinstance(vcs.get('source'), str) or not vcs['source'] or \
            root_args.get('vcs:source') != vcs['source']:
        raise ValueError('Build provenance source repository is missing or inconsistent.')
    if vcs.get('dirty') not in (None, False, 'false'):
        raise ValueError('Build provenance records a dirty source checkout.')
    return True


def collect(component, raw_manifest):
    index = raw_manifest(component['repository'] + '@' + component['digest'])
    statements = []
    platforms = {item['digest'] for item in component['platforms']}
    covered = set()
    for item in index.get('manifests', []):
        if item.get('annotations', {}).get('vnd.docker.reference.type') != 'attestation-manifest':
            continue
        target = item['annotations'].get('vnd.docker.reference.digest')
        if target not in platforms:
            raise ValueError('Attestation refers to an unexpected platform image.')
        manifest = raw_manifest(component['repository'] + '@' + item['digest'])
        for layer in manifest['layers']:
            if layer['mediaType'] != 'application/vnd.in-toto+json':
                continue
            statement = json.loads(blob(component['repository'], layer['digest']))
            if verify_statement(statement, target, component.get('revision')):
                statements.append(statement)
                covered.add(target)
    if statements and covered != platforms:
        raise ValueError('Build provenance does not cover every candidate platform.')
    return statements
