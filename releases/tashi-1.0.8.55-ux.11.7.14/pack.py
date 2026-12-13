"""Build content-addressed gzip bundles from the hash-verified game files.
The original .js scripts remain available for file URLs and older browsers.
"""
import gzip,hashlib,json,re,sys,tempfile
from pathlib import Path
from optimize import apply
from index_data import indexed

def compile_data(source):
    # Parse large pure JSON separately from the program. Never rewrite expressions.
    def optimize_literal(m):
        obj=m[2]
        try:json.loads(obj)
        except ValueError:return m[0]
        if '"__proto__"' in obj:return m[0]
        return m[1]+'JSON.parse('+json.dumps(obj,ensure_ascii=False)+');'
    return re.sub(r'^(const [A-Z][A-Z0-9_]*=)(\{[^\n\r]{80000,}\});(?=\r?$)',optimize_literal,source.decode(),flags=re.M).encode()

def generate(root,html):
    sources=html.split('<template id="loading-files">')[1].split('</template>')[0]
    urls=re.findall(r'<script data-file="([^"?]+)\?',sources)
    assert urls[0]=='assets/js/tibetan-writing.js' and urls[-1]=='assets/js/game-29.js'
    split=urls.index('assets/js/game-08.js')
    results=[]
    fast=root/'assets/fast'
    fast.mkdir(exist_ok=True)
    for group in (urls[:split],urls[split:split+1],urls[split+1:]):
        code=[]
        for name in group:
            raw=(root/name).read_bytes()
            if name.endswith('game-08.js'):
                with tempfile.TemporaryDirectory() as tmp:
                    script=Path(tmp)/name
                    script.parent.mkdir(parents=True)
                    script.write_bytes(raw)
                    apply(tmp)
                    raw=script.read_bytes()
            if name.endswith(('game-00.js','game-08.js')): raw=compile_data(raw)
            if name.endswith(("game-08.js","game-27.js")):raw=indexed(name,raw)
            code.append(raw)
        buf=b''.join(code)
        digest=hashlib.sha256(buf).hexdigest()
        file=fast/(digest[:24]+'.bin')
        data=gzip.compress(buf,compresslevel=9,mtime=0)
        file.write_bytes(data)
        assert gzip.decompress(file.read_bytes())==buf
        results.append(dict(url=file.relative_to(root).as_posix(),sha=digest,bytes=len(data),sizes=list(map(len,code))))
        print(file.name,len(data),len(buf),len(code),flush=True)
    return results

if __name__=='__main__':
    root=Path(sys.argv[1])
    html=(root/'index.html').read_text()
    expected=json.loads(re.search(r'const packets=(\[.*\]);',html)[1])
    actual=generate(root,html)
    for x,y in zip(expected,actual):
        # OS and zlib versions may change compressed size. Enforce identical decoded bytes.
        y['bytes']=x['bytes']
    if actual!=expected:raise RuntimeError('Packed program differs from the tested release')
