"""Rebuild the reviewed Tibetan hints from the verified 1.0.8.24 Pages game."""
from pathlib import Path
import base64
import gzip
import json
import sys

from tashi_hints import apply_update as apply_delta


ROOT = Path(__file__).resolve().parent
PAGES = 'https://monsheri12-ui.github.io/tashi-in-tibet/'


def apply_update(directory):
    apply_delta(directory, ROOT / 'tashi-1.0.8.25.delta')


def from_pages(directory):
    from verified_release import read_previous_site

    files = json.loads(gzip.decompress(base64.b64decode((ROOT / 'tashi-reviewed-base.txt').read_text())))
    before = {name: digest for name, digest in files.items() if name != '.nojekyll'}
    read_previous_site(directory, {'pages': PAGES, 'previous_commit': 'reviewed-hints-25', 'before': before})
    (directory / '.nojekyll').write_bytes(b'')
    apply_update(directory)


if __name__ == '__main__':
    from_pages(Path(sys.argv[1]))
