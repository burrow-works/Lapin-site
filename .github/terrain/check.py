"""The daily check of the lift and run feed (Dec 2026; Blake: "Add the 10 AM check", "since lifts will be turning").

Reads the feed as published (status.json) and lists, for resorts where it is 10 am or later (local time from
longitude), what needs a look:

  - readings held back as doubtful (collect.py's `doubted`: lifts open with every run closed, runs open with no lift
    run today, or a report not updated today): the app shows no live status for these until they add up again;
  - resorts with lifts open and no run count at all (a lifts-only reader: King Pine's "4 lifts, 0 runs");
  - readers that failed on the last run (alert.py opens its own issue only after two days).

The holding back itself happens in collect.py on every run; this only makes the list. It runs a few times a day
(Europe's, the East's and the West's 10 am) and keeps one list per UTC day: pass the open issue's body as the second
argument and that day's earlier items stay on it. Prints Markdown; empty output means nothing to fix.

    python3 .github/terrain/check.py status.json [previous-issue-body.md]
"""
import datetime as dt, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FROM_HOUR = 10
EXPECTED = ("feed lists no lifts yet",)      # a Vail feed before its resort opens (alert.py's rule)
MARK = re.compile(r"<!-- check (\{.*\}) -->")


def local_hour(now, lon):
    return (now + dt.timedelta(hours=round(lon / 15))).hour


def items(status, roster, now):
    """{rid: (section, line)} for every resort past 10 am local."""
    out = {}

    def due(rid):
        return local_hour(now, roster.get(rid, {}).get("lon", -75)) >= FROM_HOUR

    def name(rid):
        return roster.get(rid, {}).get("name", rid)

    for rid, d in sorted((status.get("doubted") or {}).items()):
        if due(rid):
            out[rid] = ("doubted", f"**{name(rid)}** (`{rid}`): {d['why']}")
    for rid, e in sorted((status.get("resorts") or {}).items()):
        if due(rid) and rid not in out and (e.get("lifts") or [0])[0] > 0 and not e.get("trails"):
            out[rid] = ("noruns", f"{name(rid)} (`{rid}`): {e['lifts'][0]} of {e['lifts'][1]} lifts")
    for rid, f in sorted((status.get("failing") or {}).items()):
        if due(rid) and rid not in out and not any(x in f.get("error", "") for x in EXPECTED):
            out[rid] = ("failing", f"{name(rid)} (`{rid}`) since {f['since'][:10]}: `{f.get('error', '')}`")
    return out


def merge(today, previous, day):
    """Keep the earlier items from the same day (an earlier run's resort may be fine again, or its lifts closed)."""
    m = MARK.search(previous or "")
    if not m:
        return today
    try:
        old = json.loads(m.group(1))
    except ValueError:
        return today
    if old.get("day") != day:
        return today
    merged = {rid: tuple(v) for rid, v in old.get("items", {}).items()}
    merged.update(today)
    return merged


SECTIONS = [
    ("doubted", "Held back from the app (the reading doesn't add up)",
     "The app shows no live status for these until a reading adds up. Check the resort's page: fix the entry in "
     "`.github/terrain/sources.json` (or its `runs`), or drop it."),
    ("noruns", "Lifts open, no run count",
     "The feed has lifts only. Add a `runs` reader in `sources.json` where the resort publishes its runs."),
    ("failing", "Readers that failed on the last run",
     "`alert.py` opens its own issue once one has failed for two days."),
]


def report(found, day, now):
    if not found:
        return ""
    lines = [f"Daily check of the lift and run feed, {day} (last run {now.strftime('%H:%M')} UTC). "
             f"{len(found)} resort(s) to look at.", ""]
    for key, title, note in SECTIONS:
        rows = sorted(line for sec, line in found.values() if sec == key)
        if rows:
            lines += [f"### {title} ({len(rows)})", "", note, ""] + [f"- {r}" for r in rows] + [""]
    lines.append("<!-- check " + json.dumps({"day": day, "items": found}, ensure_ascii=False) + " -->")
    return "\n".join(lines)


def main(status_path, previous_path=None, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    status = json.load(open(status_path))
    roster = {r["id"]: r for r in json.load(open(os.path.join(HERE, "..", "..", "resorts.json")))["resorts"]}
    previous = open(previous_path).read() if previous_path and os.path.exists(previous_path) else ""
    day = now.strftime("%Y-%m-%d")
    return report(merge(items(status, roster, now), previous, day), day, now)


if __name__ == "__main__":
    out = main(*sys.argv[1:3])
    if out:
        print(out)
