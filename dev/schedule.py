"""Keep the publish workflow's schedule in step with the phase roadmap.

The realm data is copied once an hour, and every 10 minutes on the (UTC)
day a phase launches. GitHub's cron has no year field, so the launch-day
lines are written from phases.json, and each run also checks the date.

    python dev/schedule.py          # rewrite the launch-day lines in pages.yml after editing phases.json
    python dev/schedule.py --gate   # in the workflow: should this run publish?

--gate reads GITHUB_EVENT_NAME and SCHEDULE (the cron line that started the
run) and writes go=true|false to GITHUB_OUTPUT. Only launch-day lines are
checked against the date, so a line left over from a past year does nothing.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

DEV = Path(__file__).resolve().parent
ROOT = DEV.parent
PHASES = ROOT / "phases.json"
WORKFLOW = ROOT / ".github" / "workflows" / "pages.yml"
HOURLY = "7 * * * *"  # must match the hourly line in pages.yml
BEGIN = "# launch days begin"
END = "# launch days end"


def launches():
    """[(phase, launch datetime in UTC)]"""
    phases = json.loads(PHASES.read_text(encoding="utf-8"))["phases"]
    return [
        (p["phase"], datetime.fromisoformat(p["launch"].replace("Z", "+00:00")).astimezone(timezone.utc))
        for p in phases
    ]


def launch_lines(now):
    lines = []
    for phase, at in launches():
        if at.date() >= now.date():  # upcoming launch days only
            lines.append(f'- cron: "*/10 * {at.day} {at.month} *"  # phase {phase}, {at:%Y-%m-%d}')
    return lines


def write_schedule(now):
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(rf"^( *){re.escape(BEGIN)}\n.*?^ *{re.escape(END)}$", text, re.M | re.S)
    if not match:
        sys.exit(f"{WORKFLOW} has no '{BEGIN}' / '{END}' block")
    indent = match.group(1)
    block = "\n".join([indent + BEGIN, *(indent + line for line in launch_lines(now)), indent + END])
    new = text[:match.start()] + block + text[match.end():]
    if new != text:
        WORKFLOW.write_text(new, encoding="utf-8", newline="\n")
    return new != text


def gate(now):
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    schedule = os.environ.get("SCHEDULE", "").strip()
    launch_days = {at.date() for _, at in launches()}

    if event != "schedule" or schedule == HOURLY:
        go, why = True, f"{event or 'manual'} run" if event != "schedule" else "hourly copy"
    else:
        go = now.date() in launch_days
        why = "phase launch day" if go else "not a phase launch day"

    # Remind whoever edits phases.json to refresh the cron lines.
    wanted = {re.sub(r"\s+#.*", "", line) for line in launch_lines(now)}
    present = set(re.findall(r'- cron: "[^"]+"', WORKFLOW.read_text(encoding="utf-8")))
    if not wanted <= present:
        print("::warning::pages.yml is missing launch-day schedule lines; run python dev/schedule.py and push.")

    print(f"{'Publishing' if go else 'Skipping'}: {why} ({now:%Y-%m-%d %H:%M} UTC)")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"go={'true' if go else 'false'}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gate", action="store_true", help="decide whether this workflow run publishes")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if args.gate:
        gate(now)
    else:
        print("Updated" if write_schedule(now) else "Already up to date", WORKFLOW.relative_to(ROOT))


if __name__ == "__main__":
    main()
