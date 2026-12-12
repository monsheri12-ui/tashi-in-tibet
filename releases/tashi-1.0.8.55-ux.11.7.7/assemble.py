"""Stage and assemble a hash-verified Tashi Pages release."""
import argparse
from base64 import b64decode, b64encode
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from hashlib import sha256
from http.client import IncompleteRead
import gzip
import io
import json
from os.path import commonprefix
from pathlib import Path, PurePosixPath
import tarfile
from time import sleep
from urllib.parse import quote
from urllib.request import Request, urlopen


PAGES = 'https://monsheri12-ui.github.io/tashi-in-tibet/'
CHUNK_SIZE = 80000


def digest(data):
    return sha256(data).hexdigest()


def inventory(root):
    return {path.relative_to(root).as_posix():digest(path.read_bytes())
            for path in sorted(root.rglob('*')) if path.is_file()}


def store_group(package, group, items):
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode='wb', mtime=0, compresslevel=6) as stream:
        with tarfile.open(fileobj=stream, mode='w|') as archive:
            for name, content in sorted(items.items()):
                member = tarfile.TarInfo(name)
                member.size = len(content)
                member.mode = 0o644
                archive.addfile(member, io.BytesIO(content))
    parts = {}
    data = compressed.getvalue()
    for start in range(0,len(data),CHUNK_SIZE):
        name = f'{group}-{start//CHUNK_SIZE:03}.bin'
        part = data[start:start+CHUNK_SIZE]
        path = package/name
        if not path.exists() or digest(path.read_bytes()) != digest(part):
            path.write_bytes(part)
        parts[name] = digest(part)
    return parts


def prepare(before, after, package, version):
    package.mkdir(parents=True, exist_ok=True)
    initial, target = inventory(before), inventory(after)
    changed = sorted(name for name, value in target.items() if value != initial.get(name))
    groups = {'images': {}, 'app': {}}
    deltas = {}
    for name in changed:
        content = (after/name).read_bytes()
        if name in initial and len(content) > 15000 and name.endswith(('.js','.css','.html')):
            original = (before/name).read_bytes()
            patch = text_delta(original, content)
            if len(gzip.compress(patch,2)) < len(gzip.compress(content,2)) * .7:
                content = patch
                deltas[name] = initial[name]
        groups['images' if name.startswith('assets/images/') else 'app'][name] = content
    chunks = {}
    for group, items in groups.items():
        chunks.update(store_group(package,group,items))
    data = {'version':version, 'baselineIndex':initial['index.html'], 'target':target,
            'changed':changed, 'chunks':chunks, 'deltas':deltas}
    (package/'inventory.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print(f'{version}: {len(target)} target files, {len(changed)} replacements, {len(chunks)} chunks')


def text_delta(before, after):
    old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
    offsets = [0]
    for line in old:
        offsets.append(offsets[-1] + len(line))
    edits = []
    for tag, start, stop, insert_start, insert_stop in SequenceMatcher(None, old, new).get_opcodes():
        if tag == 'equal':
            continue
        original = b''.join(old[start:stop])
        replacement = b''.join(new[insert_start:insert_stop])
        prefix = len(commonprefix((original, replacement)))
        original, replacement = original[prefix:], replacement[prefix:]
        suffix = len(commonprefix((original[::-1], replacement[::-1])))
        insert = b64encode(replacement[:len(replacement) - suffix]).decode('ascii')
        edits.append([offsets[start] + prefix, offsets[stop] - suffix, insert])
    return json.dumps(edits, separators=(',', ':')).encode()


def apply_delta(before, patch):
    parts = []
    previous = 0
    for start, stop, insert in json.loads(patch):
        if not previous <= start <= stop <= len(before):
            raise ValueError('Replacement does not match the verified baseline')
        parts.extend((before[previous:start], b64decode(insert, validate=True)))
        previous = stop
    parts.append(before[previous:])
    return b''.join(parts)


def fetch(path, version, expected=None):
    url = PAGES+quote(path,safe='/')+'?tashi-source='+quote(version,safe='')
    for attempt in range(4):
        try:
            request = Request(url,headers={'Accept-Encoding':'identity','Cache-Control':'no-cache',
                                           'User-Agent':'Tashi release verification'})
            with urlopen(request,timeout=45) as response:
                data = response.read()
            if expected and digest(data)!=expected:
                raise ValueError(f'Stale or unexpected published file: {path}')
            return data
        except (IncompleteRead, OSError, ValueError):
            if attempt==3:
                raise
            sleep(1+attempt)


def assemble(package, output, baseline=None):
    metadata = json.loads((package/'inventory.json').read_text())
    target, replacements = metadata['target'], set(metadata['changed'])
    version = metadata['version']
    expected_index = (baseline/'index.html').read_bytes() if baseline else fetch('index.html',version)
    if digest(expected_index) not in (metadata['baselineIndex'],target['index.html']):
        raise ValueError('The public game moved to a different version. Recheck the release base.')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Assembly needs an empty output directory')
    output.mkdir(parents=True, exist_ok=True)
    for name in target:
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError(f'Unsafe bundle path: {path}')

    def write(name,data):
        if digest(data)!=target[name]:
            raise ValueError(f'Unexpected digest: {name}')
        dest=output/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)

    def unpack(name, content):
        expected = metadata.get('deltas', {}).get(name)
        if not expected:
            return content
        original = (baseline/name).read_bytes() if baseline else fetch(name, version)
        if digest(original) == target[name]:
            return original
        if digest(original) != expected:
            raise ValueError(f'The baseline file changed: {name}')
        return apply_delta(original, content)

    for group in ('images','app'):
        chunks = sorted(name for name in metadata['chunks'] if name.startswith(group+'-'))
        with io.BytesIO() as bundle:
            for name in chunks:
                data=(package/name).read_bytes()
                if digest(data)!=metadata['chunks'][name]:
                    raise ValueError(f'Unexpected chunk: {name}')
                bundle.write(data)
            bundle.seek(0)
            with tarfile.open(fileobj=bundle,mode='r:gz') as archive:
                for member in archive:
                    if not member.isfile() or member.name not in replacements:
                        raise ValueError(f'Unexpected archive entry: {member.name}')
                    with archive.extractfile(member) as raw:
                        write(member.name,unpack(member.name,raw.read()))
                    replacements.remove(member.name)
    if replacements:
        raise ValueError(f'Missing overlay entries: {sorted(replacements)}')

    def carry(name):
        if baseline:
            content=(baseline/name).read_bytes()
        elif name == '.nojekyll' and target[name]==digest(b''):
            content=b''
        else:
            content=fetch(name,version,target[name])
        write(name,content)

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(carry, (name for name in target if not (output/name).exists())))
    if inventory(output)!=target:
        raise ValueError('Final package inventory differs from the tested build')
    print(f"{metadata['version']} verified byte for byte ({len(target)} files)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode',required=True)
    pack=modes.add_parser('prepare')
    for key in ('before','after','package'):
        pack.add_argument(key,type=Path)
    pack.add_argument('version')
    build=modes.add_parser('assemble')
    build.add_argument('package',type=Path)
    build.add_argument('output',type=Path)
    build.add_argument('--baseline',type=Path)
    args=parser.parse_args()
    if args.mode=='prepare':
        prepare(args.before,args.after,args.package,args.version)
    else:
        assemble(args.package,args.output,args.baseline)


if __name__=='__main__':
    main()
