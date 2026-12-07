"""Assemble the next Pages release and compare the entire output with the tested archive."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

FILES = Path(__file__).resolve().parent
META = FILES / "release-integrity.json"
PATCH = FILES / "release-integrity.patch"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def inventory(directory):
    return {p.relative_to(directory).as_posix(): digest(p.read_bytes())
            for p in directory.rglob("*") if p.is_file()}

def require_inventory(directory, expected):
    actual = inventory(directory)
    if actual != expected:
        errors = sorted(n for n in actual.keys() | expected.keys() if actual.get(n) != expected.get(n))
        raise ValueError("Unexpected game files: " + ", ".join(errors))
    print("Verified", len(actual), "files", flush=True)

def read_previous_site(directory, meta):
    directory.mkdir(exist_ok=True)
    def fetch(item):
        name, expected = item
        url = meta["pages"] + quote(name) + "?release=" + meta["previous_commit"]
        for attempt in range(4):
            try:
                req = Request(url, headers={"User-Agent": "Tashi-Pages-release"})
                with urlopen(req, timeout=60) as response:
                    body = response.read()
                if digest(body) != expected:
                    raise ValueError("Previous release checksum mismatch: " + name)
                target = directory / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
                return
            except (OSError, ValueError):
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as workers:
        list(workers.map(fetch, meta["before"].items()))

def apply_release(directory, meta, patch=PATCH):
    require_inventory(directory, meta["before"])
    if patch.stem == "calendar-visual":
        from calendar_visual_update import apply_to
        apply_to(directory, meta["previous_version"], meta["version"])
    else:
        subprocess.run(["git", "apply", "--unidiff-zero", "--whitespace=nowarn", str(patch)],
                       cwd=directory, check=True)
    if patch.stem == "release-ready":
        from split_assets import materialize
        materialize(directory)
    manifest = directory / "assets/manifest.json"
    data = json.loads(manifest.read_bytes())
    data["htmlBytes"] = (directory / "index.html").stat().st_size
    data["scriptBytes"] = sum(p.stat().st_size for p in (directory / "assets/js").glob("game-*.js"))
    manifest.write_bytes((json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    require_inventory(directory, {**meta["before"], **meta["changes"]})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-pages", action="store_true")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--shop-practice", action="store_true")
    parser.add_argument("--scene-captions", action="store_true")
    parser.add_argument("--learning-album", action="store_true")
    parser.add_argument("--startup", action="store_true")
    parser.add_argument("--viewport", action="store_true")
    parser.add_argument("--panorama", action="store_true")
    parser.add_argument("--playfield", action="store_true")
    parser.add_argument("--branches", action="store_true")
    parser.add_argument("--evening", action="store_true")
    parser.add_argument("--pagination", action="store_true")
    parser.add_argument("--objects", action="store_true")
    parser.add_argument("--lighting", action="store_true")
    parser.add_argument("--light-edges", action="store_true")
    parser.add_argument("--weather-frames", action="store_true")
    parser.add_argument("--narrow-screen", action="store_true")
    parser.add_argument("--short-menu", action="store_true")
    parser.add_argument("--compact-dialogues", action="store_true")
    parser.add_argument("--release-ready", action="store_true")
    parser.add_argument("--calendar-visual", action="store_true")
    args = parser.parse_args()
    info = json.loads(META.read_bytes())
    patch = PATCH
    stages = []
    if args.shop_practice or args.scene_captions or args.learning_album or args.startup or args.viewport or args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("shop-practice")
    if args.scene_captions or args.learning_album or args.startup or args.viewport or args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("scene-captions")
    if args.learning_album or args.startup or args.viewport or args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("learning-album")
    if args.startup or args.viewport or args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("startup")
    if args.viewport or args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("viewport")
    if args.panorama or args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("panorama")
    if args.playfield or args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("playfield")
    if args.branches or args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("branches")
    if args.evening or args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("evening")
    if args.pagination or args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("pagination")
    if args.objects or args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("objects")
    if args.lighting or args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("lighting")
    if args.light_edges or args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("light-edges")
    if args.weather_frames or args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("weather-frames")
    if args.narrow_screen or args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("narrow-screen")
    if args.short_menu or args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("short-menu")
    if args.compact_dialogues or args.release_ready or args.calendar_visual:
        stages.append("compact-dialogues")
    if args.release_ready or args.calendar_visual:
        stages.append("release-ready")
    if args.calendar_visual:
        stages.append("calendar-visual")
    for stage in stages:
        update = json.loads((FILES / (stage + ".json")).read_bytes())
        info = {"pages": info["pages"], "before": {**info["before"], **info["changes"]}, **update}
        patch = FILES / (stage + ".patch")
    if args.from_pages:
        read_previous_site(args.directory, info)
    apply_release(args.directory, info, patch)
    if args.calendar_visual:
        from tashi_december import apply_update
        apply_update(args.directory)
        from tashi_hints import apply_update as apply_hints
        apply_hints(args.directory)
        from tashi_room_release import apply_update as apply_room_release
        apply_room_release(args.directory)
        from tashi_line_release import apply_update as apply_line_release
        apply_line_release(args.directory)
        from tashi_reviewed_release import apply_update as apply_reviewed_release
        apply_reviewed_release(args.directory)
        from tashi_context_release import apply_update as apply_context_release
        apply_context_release(args.directory)
