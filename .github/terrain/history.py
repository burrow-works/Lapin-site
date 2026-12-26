#!/usr/bin/env python3
"""How open each resort was, day by day: the history behind a "% of the mountain open" chart (Dec 2026).

    python3 history.py add out/status.json hist/          add this run's readings to hist/YYYY-MM.json
    python3 history.py backfill logs/ hist/               the same from saved terrain-status run logs
    python3 history.py check hist/                        print days and resorts per month

One file per month, hist/2026-12.json, kept small (compact JSON, one row per resort per day):

    {"format": 1, "month": "2026-12",
     "fields": ["liftsOpen", "liftsTotal", "runsOpen", "runsTotal"],
     "days": {"2026-12-25": {"killington-pico": [6, 19, 22, 155], "boreal-mountain-resort": [8, 8, null, null], ...}}}

The day is the resort's own ski day (collect.local_day: local time from its longitude, the day starting at 4 am), taken
from the reading's own time ("at"), so a reading kept from an earlier run lands on its own day. The open counts are the
day's peak, the most seen open in any reading that day (after closing a page says "0 of 12", which isn't the day);
liftsPeak, which collect.py already keeps for the day, counts too. The totals are the latest reading's. A count the
resort doesn't publish is null; a total of 0 (a feed with nothing listed yet) is no reading. Only readings the feed
shows go in: the doubted ones (the reading doesn't add up) and the unread ones stay out, as they stay out of the app.

% open = runsOpen / runsTotal where there are runs, else liftsOpen / liftsTotal.

The terrain-status job keeps these files on the `terrain-history` branch: it clones that branch, adds the run and pushes
one commit that replaces the last, so the branch stays one commit deep. If it can't read the branch it pushes nothing
(see the workflow), so a failed fetch never replaces the history with an empty one.
"""
import datetime as dt
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402  (local_day)

FIELDS = ["liftsOpen", "liftsTotal", "runsOpen", "runsTotal"]
STALE = dt.timedelta(hours=36)


def parse(t):
    return dt.datetime.strptime(t[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)


def roster_lon():
    path = os.path.join(HERE, "..", "..", "resorts.json")
    return {r["id"]: r.get("lon", -75) for r in json.load(open(path))["resorts"]}


def pair(v):
    """[open, total] or None: a count with a total of 0, or no count, is no reading."""
    if not v or len(v) != 2 or v[1] in (None, 0):
        return None
    return [int(v[0]), int(v[1])]


def load(hist_dir, month):
    path = os.path.join(hist_dir, f"{month}.json")
    if os.path.exists(path):
        return json.load(open(path))
    return {"format": 1, "month": month, "fields": FIELDS, "days": {}}


def merge(row, lifts, peak, trails):
    """row: the day's [liftsOpen, liftsTotal, runsOpen, runsTotal] so far (or None); the reading's counts."""
    row = list(row) if row else [None, None, None, None]
    if lifts:
        top = max(lifts[0], peak or 0)
        row[0] = top if row[0] is None else max(row[0], top)
        row[1] = lifts[1]
    if trails:
        row[2] = trails[0] if row[2] is None else max(row[2], trails[0])
        row[3] = trails[1]
    return row


class Store:
    def __init__(self, hist_dir):
        self.dir, self.months = hist_dir, {}

    def add(self, rid, at, lon, lifts, peak, trails, run):
        """run: when the run that showed this reading ran. The feed keeps a resort's last good reading while its page
        fails, so a reading can be older than the run; one more than STALE older says nothing about that day."""
        lifts, trails = pair(lifts), pair(trails)
        if not lifts and not trails:
            return False
        when = parse(at)
        if run - when > STALE:
            return False
        day = collect.local_day(when, lon)
        month = day[:7]
        doc = self.months.get(month) or self.months.setdefault(month, load(self.dir, month))
        days = doc["days"].setdefault(day, {})
        days[rid] = merge(days.get(rid), lifts, peak, trails)
        return True

    def save(self):
        os.makedirs(self.dir, exist_ok=True)
        for month, doc in self.months.items():
            doc["days"] = {d: dict(sorted(r.items())) for d, r in sorted(doc["days"].items())}
            with open(os.path.join(self.dir, f"{month}.json"), "w") as f:
                json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
                f.write("\n")


def add_status(status_path, hist_dir):
    lon = roster_lon()
    store, n = Store(hist_dir), 0
    doc = json.load(open(status_path))
    run = parse(doc["asOf"])
    for rid, e in doc.get("resorts", {}).items():
        if e.get("at") and store.add(rid, e["at"], lon.get(rid, -75), e.get("lifts"), e.get("liftsPeak"), e.get("trails"),
                                     run):
            n += 1
    store.save()
    print(f"history: {n} resorts added")


# A resort line in a terrain-status run log (collect.py's main): "  killington-pico: lifts [6, 19] (peak 7) trails
# [22, 155] at 2026-12-25T15:37:58Z"; the "(peak n)" part from Dec 7 on.
LINE = re.compile(r"^(\S+)\s{3}([a-z0-9-]+): lifts (\[\d+, \d+\]|None)(?: \(peak (\d+|None)\))? trails (\[\d+, \d+\]|None) "
                  r"at (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)\s*$")


def backfill(log_dir, hist_dir):
    lon = roster_lon()
    store, lines, runs = Store(hist_dir), 0, 0
    for path in sorted(glob.glob(os.path.join(log_dir, "*.log"))):
        runs += 1
        for raw in open(path, errors="replace"):
            m = LINE.match(raw.rstrip("\n"))
            if not m:
                continue
            stamp, rid, lifts, peak, trails, at = m.groups()
            lifts = json.loads(lifts) if lifts != "None" else None
            trails = json.loads(trails) if trails != "None" else None
            peak = int(peak) if peak and peak != "None" else None
            if store.add(rid, at, lon.get(rid, -75), lifts, peak, trails, parse(stamp)):
                lines += 1
    store.save()
    print(f"history: {lines} readings from {runs} run logs")


def check(hist_dir):
    for path in sorted(glob.glob(os.path.join(hist_dir, "*.json"))):
        doc = json.load(open(path))
        days = doc["days"]
        resorts = {r for d in days.values() for r in d}
        print(f"{doc['month']}: {len(days)} days, {len(resorts)} resorts, {os.path.getsize(path) // 1024} KB")
        for d in sorted(days):
            print(f"  {d}: {len(days[d])} resorts")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "add":
        add_status(sys.argv[2], sys.argv[3])
    elif cmd == "backfill":
        backfill(sys.argv[2], sys.argv[3])
    elif cmd == "check":
        check(sys.argv[2])
    else:
        sys.exit(__doc__)
