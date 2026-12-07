"""Apply the release to an exact prior game, including the public Pages fallback."""
from base64 import b64decode
from gzip import decompress
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import json
import sys

from tashi_hints import apply_update as apply_delta


ROOT = Path(__file__).resolve().parent
PAGES = 'https://monsheri12-ui.github.io/tashi-in-tibet/'


def apply_update(directory):
    apply_delta(directory, ROOT / 'tashi-1.0.8.23.delta')


def from_pages(directory):
    from verified_release import read_previous_site

    inventory = json.loads(decompress(b64decode((ROOT / 'tashi-room-base.txt').read_text())))
    with urlopen(PAGES + 'index.html?verify=1.0.8.23', timeout=30) as response:
        published = sha256(response.read()).hexdigest()
    files = inventory['1.0.8.22'] if published == inventory['1.0.8.22']['index.html'] else inventory['1.0.8.21']
    if published != files['index.html']:
        raise ValueError('Pages does not contain either of the verified bases for 1.0.8.23')

    # Pages may omit the Jekyll control file from public URLs. Its exact empty
    # bytes are known and are included in the final inventory verification.
    before = {name: digest for name, digest in files.items() if name != '.nojekyll'}
    read_previous_site(directory, {'pages': PAGES, 'previous_commit': published[:12], 'before': before})
    (directory / '.nojekyll').write_bytes(b'')
    if files is inventory['1.0.8.21']:
        apply_delta(directory)
    apply_update(directory)


if __name__ == '__main__':
    from_pages(Path(sys.argv[1]))
