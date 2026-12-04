"""Move coloring masks to deterministic, standalone scripts loaded per page."""
import hashlib
import json
import re
from pathlib import Path
from weekly_language import materialize_weekly_language


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def materialize(directory):
    materialize_weekly_language(directory)
    code = directory / "assets/js/game-08.js"
    source = code.read_text(encoding="utf-8")
    line = re.search(r"^const ARTBOOK_DATA=(.+);$", source, re.M)
    if line is None:
        raise ValueError("ARTBOOK_DATA not found")
    catalog = json.loads(line[1])
    pages = [page for book in catalog["books"] for page in book["pages"]]
    # Earlier work is exported with its full drawing definitions.
    generated = {}
    for page in pages:
        regions = page["regions"]
        if not regions or not all(isinstance(region.get("runs"), list) for region in regions):
            raise ValueError("Expected coloring runs in " + page["id"])
        payload = compact([[region["id"], region.pop("runs")] for region in regions])
        stem = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
        relative = f"assets/coloring/{stem}.asset.js"
        data = f"GameArtBookRaster.registerMask({compact(relative)},{payload});\n"
        if relative in generated and generated[relative] != data:
            raise ValueError("Coloring mask hash collision")
        generated[relative] = data
        page["paintMap"] = relative
    for relative, body in generated.items():
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    code.write_text(source[:line.start()] + "const ARTBOOK_DATA=" + compact(catalog) + ";" + source[line.end():], encoding="utf-8")
    return set(generated)


if __name__ == "__main__":
    import sys
    print(len(materialize(Path(sys.argv[1]))), "coloring masks detached")
