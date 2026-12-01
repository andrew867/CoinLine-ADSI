"""Download and verify every pinned descriptor asset for the offline experiment."""
import json
from pathlib import Path
import sys

sys.path.insert(0, '/build-input')
from prepare import descriptor_assets, download, verify

metadata = json.loads(Path('/build-input/source.json').read_text())
root = Path('/inputs')
for asset in metadata['assets']:
    path = root / asset['name']
    if path.exists():
        raise ValueError('Fetch experiment requires new inputs.')
    download(asset, path, root / (asset['name'] + '.retrieval.json'))
    verify(path, asset)
required = descriptor_assets(root / metadata['descriptor'], metadata['version'])
assert set(required) == {asset['name'] for asset in metadata['assets']} - {metadata['descriptor']}
for name, asset in required.items():
    verify(root / name, asset)
print('All pinned source and descriptor assets verified.')
