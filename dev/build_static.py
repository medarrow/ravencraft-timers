"""Build the static (GitHub Pages) copy of the raid timers page.

The realm API doesn't let other sites read it from the browser (no CORS
headers), so a static host can't ask it directly. Instead this script
copies the page into an output folder and saves the realm's current answer
next to it as api/resets, which is the path the page already fetches.

The copy is marked "snapshot": true, which tells the page to use the
visitor's clock rather than the copy's timestamp. Reset times roll forward
on their own, so an older copy still shows the right countdowns.

    python dev/build_static.py                      # writes _site/
    python dev/build_static.py --out build --previous https://example.github.io/timers/api/resets

When the realm API can't be reached, the previous published copy (--previous)
is reused, and failing that the saved sample in dev/sample-resets.json.
"""
import argparse
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

DEV = Path(__file__).resolve().parent
ROOT = DEV.parent
SITE_FILES = ["index.html", "phases.json", "raven.jpg"]
UPSTREAM = "https://timers.ravencraft.io/api/resets"


def fetch_json(url):
    # The realm API refuses Python's default user agent.
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.4.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as res:
        data = json.loads(res.read())
    if not isinstance(data.get("resets"), list) or "now" not in data:
        raise ValueError("not a resets answer")
    return data


def realm_data(previous):
    try:
        return fetch_json(UPSTREAM), "realm API"
    except Exception as err:  # noqa: BLE001
        print(f"Realm API unavailable: {err}", file=sys.stderr)
    if previous:
        try:
            return fetch_json(previous), "previous published copy"
        except Exception as err:  # noqa: BLE001
            print(f"Previous copy unavailable: {err}", file=sys.stderr)
    data = json.loads((DEV / "sample-resets.json").read_text(encoding="utf-8"))
    data["now"] = int(time.time())
    return data, "sample data"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "_site"), help="output folder (replaced)")
    parser.add_argument("--previous", help="URL of the currently published api/resets, used if the realm is down")
    args = parser.parse_args()

    out = Path(args.out).resolve()
    if out in (ROOT, DEV) or ROOT.is_relative_to(out):
        sys.exit(f"Refusing to replace {out}")
    if out.exists():
        shutil.rmtree(out)
    (out / "api").mkdir(parents=True)

    for name in SITE_FILES:
        shutil.copy2(ROOT / name, out / name)
    (out / ".nojekyll").touch()

    data, source = realm_data(args.previous)
    data["snapshot"] = True
    (out / "api" / "resets").write_text(json.dumps(data), encoding="utf-8")
    print(f"Built {out} with {source} ({len(data['resets'])} raids, phase {data.get('phase')})")
    if source == "sample data":
        # Still publish, but flag it so the workflow run shows a warning.
        print("::warning::Published the saved sample data; the realm API and the previous copy were unreachable.")


if __name__ == "__main__":
    main()
