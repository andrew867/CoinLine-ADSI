"""Require actual-image source joins and rejection of changed retained materials."""

import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.kerberos_materials import digest, inputs, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    candidate = json.loads(args.candidate.read_text())
    review = json.loads(args.review.read_text())
    assert review['candidate_sha256'] == digest(args.candidate)
    assert review['source_commit'] == candidate['source_commit']
    controls = ROOT / 'build/kerberos-materials-controls'
    controls.mkdir()
    report = {'source_commit': candidate['source_commit'], 'candidate_sha256': digest(args.candidate),
              'complete': False, 'distribution_approved': False, 'components': {}}
    try:
        for name in ('app', 'postgres'):
            selected = review['components'][name]
            image = candidate['components'][name]
            expected_image = image['repository'] + '@' + image['digest']
            assert selected['image'] == expected_image
            path = args.review.parent / (name + '.kerberos-materials.json')
            asset = next(row for row in selected['assets'] if row['name'] == path.name)
            assert digest(path) == asset['sha256']
            actual = json.loads(path.read_text())
            assert actual['complete'] and actual['image'] == expected_image and not actual['rebuild_substitution_used']
            directory = args.review.parent / (name + '-kerberos-materials')
            assert digest(directory / 'build-manifest.json') == actual['manifest_sha256']
            assert digest(args.review.parent / actual['archive']) == actual['archive_sha256']
            # Revalidate a fresh exact copy before testing changed copies.
            baseline = controls / name / 'baseline'
            baseline.mkdir(parents=True)
            for folder in ('source', 'build-info'):
                shutil.copytree(directory / folder, baseline / folder)
            shutil.copyfile(directory / 'build-manifest.json', baseline / 'build-manifest.json')
            manifest = validate(baseline, ROOT)
            results = {}
            for case, expected in (('source', 'length or digest differs'),
                                   ('build-info', 'build-information hash differs'),
                                   ('input', 'manifest differs from the selected source inputs')):
                attempt = controls / name / case
                shutil.copytree(baseline, attempt)
                expected_root = ROOT
                if case == 'input':
                    expected_root = controls / name / 'changed-project-input'
                    for relative, original in inputs(ROOT).items():
                        target = expected_root / ('LICENSE' if relative == 'PROJECT-LICENSE' else 'deploy/krb5/' + relative)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(original, target)
                    changed = expected_root / 'deploy/krb5/build.py'
                elif case == 'source':
                    changed = next((attempt / 'source').glob('*.orig.tar.gz'))
                else:
                    changed = attempt / 'build-info' / manifest['build_info']['name']
                with changed.open('r+b') as target:
                    original = target.read(1)
                    target.seek(0)
                    target.write(bytes([original[0] ^ 1]))
                try:
                    validate(attempt, expected_root)
                except ValueError as error:
                    if expected not in str(error):
                        raise
                    results[case] = {'rejected': True, 'reason': str(error)}
                else:
                    raise AssertionError('Changed actual material was accepted: ' + case)
            assert digest(directory / 'build-manifest.json') == actual['manifest_sha256']
            report['components'][name] = {'image': expected_image, 'material_report_sha256': digest(path),
                                         'exact_join_revalidated': True, 'negative_controls': results}
        report['complete'] = True
    finally:
        with args.output.open('x') as target:
            json.dump(report, target, indent=2)
    print('Actual app/database source joins and all changed-source/build-info/input controls passed.')


if __name__ == '__main__':
    main()
