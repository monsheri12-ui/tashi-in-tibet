"""Apply the content changes to the assembled 1.0.8.21 site and verify its exact output."""
import base64
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath

PAYLOAD = Path(__file__).with_name("tashi-1.0.8.22.delta")

def inventory_hash(root):
    files = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in root.rglob("*") if path.is_file()}
    manifest = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return len(files), hashlib.sha256(manifest).hexdigest()

def apply_update(root, payload=PAYLOAD):
    package = json.loads(gzip.decompress(base64.b64decode(payload.read_text())))
    if inventory_hash(root)[1] != package["from"]:
        raise ValueError("The base game differs from the verified previous release")
    for name, operations in package["files"].items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid path in the game update")
        target = root.joinpath(*relative.parts)
        old = target.read_bytes() if target.exists() else b""
        updated = bytearray()
        for operation in operations:
            if isinstance(operation, str):
                updated.extend(base64.b64decode(operation, validate=True))
            else:
                start, length = operation
                if not 0 <= start <= start + length <= len(old):
                    raise ValueError("Invalid byte range in " + name)
                updated.extend(old[start:start + length])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(updated)
    total, actual = inventory_hash(root)
    if actual != package["to"]:
        raise ValueError("The assembled game differs from the tested release")
    print("Verified Tashi", package["version"], "with", total, "files", flush=True)

if __name__ == "__main__":
    import sys
    apply_update(Path(sys.argv[1]))
