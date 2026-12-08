"""Local preview server for the raid reset timers page.

Serves the site folder (the parent of this dev/ folder) and answers
/api/resets by fetching the live realm API. When the live API can't be
reached, or with --offline, it answers from dev/sample-resets.json instead.

    python dev/serve.py              # live data, falls back to the sample
    python dev/serve.py --offline    # sample data only
    python dev/serve.py --port 9000
    python dev/serve.py --open       # also open the page in the browser

Or double-click preview-live.bat / preview-sample.bat in the site folder.

Phase previews: the page gets a small "Preview" panel (injected by this
server only) for showing the site as it would look in content phase 0-6,
using the roadmap in phases.json. The choice lives in the page URL:

    /?phase=3&clock=launch   phase 3, clock running from 5 minutes after its launch
    /?phase=3&clock=today    phase 3 unlocks, but at today's date

The page's own fetch of api/resets carries that URL as its Referer, which
is how the API answer is simulated without changing index.html. The same
parameters also work on /api/resets itself, for testing with curl.

Only the standard library is used. The dev/ folder itself is not served,
and doesn't need to be deployed.
"""
import argparse
import copy
import http.server
import json
import math
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

DEV = Path(__file__).resolve().parent
ROOT = DEV.parent
SAMPLE = DEV / "sample-resets.json"
PHASES = ROOT / "phases.json"  # shipped with the site; the page shows launch dates from it too
OVERLAY = DEV / "overlay.js"
UPSTREAM = "https://timers.ravencraft.io/api/resets"

DAY = 86400
LAUNCH_LEAD = 5 * 60  # simulated clock starts this long after a phase opens


def sample_payload():
    """The saved response, with the clock moved to now.

    The page rolls each nextReset forward by its cycle, so stale reset
    times in the sample still land on the right future dates.
    """
    data = json.loads(SAMPLE.read_text(encoding="utf-8"))
    data["now"] = int(time.time())
    return data


def live_payload():
    # The realm API refuses Python's default user agent.
    req = urllib.request.Request(UPSTREAM, headers={"User-Agent": "curl/8.4.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read())


def load_phases():
    return json.loads(PHASES.read_text(encoding="utf-8"))


def phase_launches():
    """{phase number: launch as unix seconds}"""
    out = {}
    for p in load_phases()["phases"]:
        when = datetime.fromisoformat(p["launch"].replace("Z", "+00:00"))
        out[p["phase"]] = int(when.timestamp())
    return out


def next_after(anchor, period, now):
    """The first reset on anchor's cycle strictly after now, in either direction."""
    nxt = anchor + math.ceil((now - anchor) / period) * period
    return nxt + period if nxt <= now else nxt


def simulate(data, phase, clock, t0, real_now):
    """Rewrite an API answer as if the realm were in content `phase`.

    Raids keep their real cycle when they have one. A raid this preview
    opens early gets the cycle of an open raid with the same reset length
    (so all weekly raids reset together), or else a cycle starting at the
    realm's reset hour the day after its phase launches.
    """
    launches = phase_launches()
    if clock == "launch" and phase in launches:
        now = launches[phase] + LAUNCH_LEAD + max(0, real_now - t0 if t0 else 0)
    else:
        now = real_now

    data = copy.deepcopy(data)
    raids = data["resets"]
    with_cycle = [r for r in raids if r.get("nextReset") is not None]
    reset_hour = with_cycle[0]["nextReset"] % DAY if with_cycle else 4 * 3600
    anchors = {}
    for r in with_cycle:
        anchors.setdefault(r["resetDays"], r["nextReset"])

    for r in raids:
        period = r["resetDays"] * DAY
        if r["requiredPhase"] > phase:
            r.update(locked=True, nextReset=None, projected=False, activeInstances=0)
            continue
        anchor = r.get("nextReset")
        if anchor is None and r.get("locked"):
            anchor = anchors.get(r["resetDays"])
            if anchor is None:
                launch = launches.get(r["requiredPhase"], now)
                anchor = launch // DAY * DAY + reset_hour
                if anchor <= launch:
                    anchor += DAY
                anchors[r["resetDays"]] = anchor
            r.update(activeInstances=0, projected=False, simulated=True)
        r["locked"] = False
        if anchor is not None:
            r["nextReset"] = next_after(anchor, period, now)

    # Same order as the realm API: soonest reset first, then open raids
    # without a cycle, then locked raids by phase.
    raids.sort(key=lambda r: (
        r["locked"],
        r.get("nextReset") is None,
        r.get("nextReset") or 0,
        r["requiredPhase"],
    ))
    data.update(now=int(now), phase=phase, preview={"phase": phase, "clock": clock})
    return data


def preview_params(query):
    """(phase, clock, t0) from a query string, or None when it asks for no preview."""
    q = urllib.parse.parse_qs(query)
    try:
        phase = int(q["phase"][0])
    except (KeyError, ValueError):
        return None
    clock = q.get("clock", ["launch"])[0]
    clock = clock if clock in ("launch", "today") else "launch"
    try:
        t0 = int(q.get("t0", ["0"])[0])
    except ValueError:
        t0 = 0
    return phase, clock, t0


class Handler(http.server.SimpleHTTPRequestHandler):
    offline = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/api/resets":
            self.send_resets(url.query)
        elif url.path in ("/", "/index.html"):
            self.send_page()
        elif url.path == "/__preview/overlay.js":
            self.send_bytes(OVERLAY.read_bytes(), "text/javascript; charset=utf-8")
        elif url.path == "/dev" or url.path.startswith("/dev/"):
            self.send_error(404)
        else:
            super().do_GET()

    def send_bytes(self, body, content_type, headers=()):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_page(self):
        """index.html with the preview panel added; the file on disk is untouched."""
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        config = {"source": "sample" if self.offline else "live", **load_phases()}
        inject = (
            f"<script>window.__PREVIEW__ = {json.dumps(config)};</script>\n"
            '  <script src="/__preview/overlay.js"></script>\n'
            "</head>"
        )
        html = html.replace("</head>", inject, 1)
        self.send_bytes(html.encode("utf-8"), "text/html; charset=utf-8")

    def send_resets(self, query):
        source = "sample"
        if self.offline:
            data = sample_payload()
        else:
            try:
                data, source = live_payload(), "live"
            except Exception as err:  # noqa: BLE001 - any failure falls back to the sample
                self.log_message("live API unavailable (%s); serving sample data", err)
                data = sample_payload()

        # Preview settings come from this request's own query, else from the page that asked.
        params = preview_params(query)
        if params is None:
            referer = self.headers.get("Referer")
            params = preview_params(urllib.parse.urlsplit(referer).query) if referer else None
        if params:
            data = simulate(data, *params, real_now=data["now"] if source == "live" else int(time.time()))
            source += f", phase {params[0]} preview"

        self.send_bytes(json.dumps(data).encode(), "application/json", [("X-Preview-Source", source)])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--offline", action="store_true", help="serve dev/sample-resets.json only")
    parser.add_argument("--open", action="store_true", help="open the page in the default browser")
    args = parser.parse_args()

    Handler.offline = args.offline
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://localhost:{args.port}/"
    mode = "sample data" if args.offline else "live data (sample fallback)"
    print(f"Serving {ROOT} on {url} with {mode}", flush=True)
    print("Use the Preview panel on the page to try content phases 0-6.", flush=True)
    print("Close this window or press Ctrl+C to stop.", flush=True)
    if args.open:
        webbrowser.open(url)  # the socket is already listening, so the page can load
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
