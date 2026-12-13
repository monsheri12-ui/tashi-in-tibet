"""Compact two embedded graphics tables in game-08.js, with lossless verification.

Run once on a fresh build. Pure Python standard library. Neither the build nor
the browser needs a compression library. The browser expands only the requested
atlas or retired drawing region, synchronously, on first use.
"""
import argparse
import gzip
import json
import re
from pathlib import Path

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'
NAMES = ('ARTBOOK_DATA', 'REGIONAL_ART')


def dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def encode(numbers):
    # Signed differences as zig-zag integers. Each symbol carries five data
    # bits and one continuation bit. The alphabet is safe in JSON strings.
    chunks = []
    for value in numbers:
        if type(value) is not int or abs(value) >= 1 << 29:
            raise ValueError('Unexpected graphics coordinate')
        n = 2 * value if value >= 0 else -2 * value - 1
        while n >= 32:
            chunks.append(ALPHABET[32 + (n & 31)])
            n >>= 5
        chunks.append(ALPHABET[n])
    return ''.join(chunks)


def decode(text):
    n = shift = 0
    for ch in text:
        v = ALPHABET.index(ch)
        n |= (v & 31) << shift
        if v < 32:
            yield (n >> 1) ^ -(n & 1)
            n = shift = 0
        else:
            shift += 5
    if shift:
        raise ValueError('Truncated graphics data')


def pack_clip(rows):
    left = right = y = 0
    for x, top, w, h in rows:
        # Rectangles partition consecutive scan lines. Both the left and
        # right edge usually change by one or two pixels between rows.
        if top != y or w <= 0 or h <= 0:
            raise ValueError('Unsupported atlas mask geometry')
        yield x - left
        yield x + w - right
        yield h - 1
        left, right, y = x, x + w, y + h


def unpack_clip(text):
    source = decode(text)
    x = end = y = 0
    result = []
    for delta in source:
        x += delta
        end += next(source)
        height = 1 + next(source)
        result.append([x, y, end - x, height])
        y += height
    return result


def pack_runs(runs, width):
    # Predict a run by translating the previous one one line down.
    start, length = -width, 0
    for index in range(0, len(runs), 2):
        a, b = runs[index:index + 2]
        yield a - start - width
        yield b - length
        start, length = a, b


def unpack_runs(text, width):
    source = decode(text)
    start, length = -width, 0
    runs = []
    for delta in source:
        start += width + delta
        length += next(source)
        runs.extend([start, length])
    return runs


def transform(name, data, unpack=False):
    if name == 'REGIONAL_ART':
        for atlas in data['atlases'].values():
            atlas['clips'] = [unpack_clip(c) if unpack else encode(pack_clip(c))
                              for c in atlas['clips']]
    elif name == 'ARTBOOK_DATA':
        for page in data['retiredPages'].values():
            for region in page['regions']:
                if 'runs' in region:
                    width, runs = page['width'], region['runs']
                    region['runs'] = (unpack_runs(runs, width) if unpack else
                                      encode(pack_runs(runs, width)))
    else:
        raise ValueError(name)
    return data


# Keep each declaration self-contained and preserve its position. A first
# read restores the original writable, enumerable property; writes before a
# first read also work. No fetch, promises, new globals or save format changes.
JS_COMMON = """
function lazy(obj,key,expand){
 const packed=obj[key];
 const save=value=>{Object.defineProperty(obj,key,{value,writable:true,configurable:true,enumerable:true});return value;};
 Object.defineProperty(obj,key,{configurable:true,enumerable:true,get(){return save(expand(packed));},set:save});
}
function reader(s){
 let i=0;
 return {more:()=>i<s.length,next(){
  let n=0,b=0,v;
  do{v='@alphabet@'.indexOf(s[i++]);n|=(v&31)<<b;b+=5;}while(v>=32);
  return (n>>>1)^-(n&1);
 }};
}
""".replace('@alphabet@', ALPHABET)
JS_BODY = {
    'REGIONAL_ART': """
function cell(s){
 const d=reader(s),rows=[];
 let left=0,right=0,y=0;
 while(d.more()){
  left+=d.next();right+=d.next();
  const h=1+d.next();
  rows.push([left,y,right-left,h]);y+=h;
 }
 return rows;
}
for(const a of Object.values(data.atlases))lazy(a,'clips',packed=>packed.map(cell));
""",
    'ARTBOOK_DATA': """
for(const page of Object.values(data.retiredPages))for(const region of page.regions){
 if(typeof region.runs==='string')lazy(region,'runs',s=>{
  const d=reader(s),runs=[];
  let start=-page.width,len=0;
  while(d.more()){
   start+=page.width+d.next();len+=d.next();
   runs.push(start,len);
  }
  return runs;
 });
}
"""
}


def pack_constant(name, raw):
    packed = dump(transform(name, json.loads(raw)))
    restored = dump(transform(name, json.loads(packed), unpack=True))
    if restored.encode('utf-8') != raw.encode('utf-8'):
        raise ValueError('Graphics round trip failed: ' + name)
    js = ''.join(line.strip() for line in (JS_COMMON + JS_BODY[name]).splitlines())
    return '(data=>{' + js + 'return data;})(' + packed + ')'


def apply(build):
    target = Path(build) / 'assets/js/game-08.js'
    source = target.read_bytes().decode('utf-8')
    for name in NAMES:
        declaration = re.compile(r'^const ' + name + r'=(\{[^\r\n]*\});(?=\r?$)', re.M)
        matches = list(declaration.finditer(source))
        if len(matches) != 1:
            raise ValueError('Expected one original declaration of ' + name)
        old = matches[0].group(1)
        new = pack_constant(name, old)
        before, after = old.encode('utf-8'), new.encode('utf-8')
        old_gzip = len(gzip.compress(before, compresslevel=6, mtime=0))
        new_gzip = len(gzip.compress(after, compresslevel=6, mtime=0))
        if new_gzip >= old_gzip:
            raise ValueError('No gzip reduction for ' + name)
        print(f'{name}: {len(before)} -> {len(after)} B, gzip -6 {old_gzip} -> {new_gzip} B, byte check OK')
        start, end = matches[0].span(1)
        source = source[:start] + new + source[end:]
    target.write_bytes(source.encode('utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, help='Path to the main game directory')
    apply(parser.parse_args().build)
