"""Print the commands that put the contract page's files in the site's bucket, in the order DEPLOY.md section 12b asks.

Prints and runs nothing. Give the bucket folder. The files are the bundle that build_site_data.py and
build_site_article.py wrote, by default the history-drawn design's (site_tab/data/elnino_windows/), which the page
reads from data/snapshots/elnino/windows/ since the Letter's revision of 14 Dec 2026.

    python3 -I site_tab/upload_plan.py s3://<bucket>/data/snapshots/elnino/windows/ [bundle folder]

Only the files the bundle names are listed. model.json names each .bin file and letter.json each figure image, and
those names carry their content hash, so they go first with a year's immutable cache. letter.json goes next and
model.json last, with the JSON files' five-minute header, so no reader gets a model.json whose files are not there
yet. One `aws s3 cp` per file, nothing synced and nothing deleted. The checks printed after them read each kind of
file's headers back from the live host.
"""
from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = "https://weather.weatherclimatehumansystems.org"
IMMUTABLE = "public, max-age=31536000, immutable"
SHORT = "public, max-age=300, stale-while-revalidate=3600, stale-if-error=86400"


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def main():
    args = sys.argv[1:]
    if not args or not re.fullmatch(r"s3://[^/]+/.+/", args[0]):
        sys.exit(__doc__)
    dest = args[0]
    folder = Path(args[1]) if len(args) > 1 else HERE / "data" / "elnino_windows"
    model = json.loads((folder / "model.json").read_text())
    letter = json.loads((folder / "letter.json").read_text()) if (folder / "letter.json").is_file() else {}
    bins = sorted({s for s in strings(model) if s.endswith(".bin")})
    images = sorted({s for s in strings(letter) if re.fullmatch(r"letter/[0-9a-f]+\.png", s)})
    missing = [n for n in bins + images if not (folder / n).is_file()]
    if missing:
        sys.exit("the bundle names files it does not have: " + ", ".join(missing))
    named = set(bins + images + ["model.json", "letter.json"])
    unnamed = sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()
                     and str(p.relative_to(folder)) not in named)

    def cp(name, kind, cache):
        return (f"aws s3 cp {shlex.quote(str(folder / name))} {shlex.quote(dest + name)} "
                f"--content-type {kind} --cache-control {shlex.quote(cache)}")

    size = sum((folder / n).stat().st_size for n in named if (folder / n).is_file())
    print(f"# {len(bins)} .bin files, {len(images)} images, letter.json and model.json from {folder} "
          f"({size / 1e6:.1f} MB), model.json written {model.get('written')}")
    print("# 1. the files the JSON names, each under its content hash")
    for n in bins:
        print(cp(n, "application/octet-stream", IMMUTABLE))
    for n in images:
        print(cp(n, "image/png", IMMUTABLE))
    print("# 2. the text, then the model last")
    if letter:
        print(cp("letter.json", "application/json", SHORT))
    print(cp("model.json", "application/json", SHORT))
    if unnamed:
        print("# not listed, since the bundle does not name them: " + ", ".join(unnamed))
    url = HOST + "/" + dest.split("/", 3)[3]
    print("# 3. checks on the live host: each returns 200 with its type and cache header")
    for n in ["model.json"] + (["letter.json"] if letter else []) + bins[:1] + images[:1]:
        print(f"curl -sI {shlex.quote(url + n)} | grep -i -E '^(HTTP|content-type|cache-control)'")
    print(f"curl -s {shlex.quote(url + 'model.json')} | python3 -c "
          f"'import json, sys; print(json.load(sys.stdin)[\"written\"])'   # should print {model.get('written')}")


if __name__ == "__main__":
    main()
