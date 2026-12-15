"""Readers that have been failing for a while (Dec 2026): each one is written for one resort's page and breaks when
the resort redesigns it. Prints a Markdown list of sources that have failed without a break for DAYS or more, leaving
out the expected ones (a Vail feed with no lifts before the resort opens). Empty output means nothing to report.

    python3 .github/terrain/alert.py out/status.json
"""
import datetime as dt, json, os, sys

DAYS = 2
# A Vail feed lists no lifts before its resort opens. Dec 2026: a flat 10 days flagged nine resorts (Mount Sunapee
# "paused" after its first days, four Ohio hills held back by a warm start) whose feeds were fine: Vail's other
# resorts read through the same reader, so an empty feed at one resort is that resort's season, not a broken reader.
# It is expected until the resort's confirmed opening day (events.json `seasons`, no `target`) is EXPECTED_AFTER_OPENING
# days past; with no confirmed date, for EXPECTED_DAYS from the first failure.
EXPECTED, EXPECTED_DAYS, EXPECTED_AFTER_OPENING = ("feed lists no lifts yet",), 30, 2
EVENTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "events.json")


def seasons():
    try:
        return json.load(open(EVENTS)).get("seasons") or {}
    except (OSError, ValueError):
        return {}


def expected_until(rid, since, dates):
    """When an empty Vail feed for `rid` stops being expected."""
    row = dates.get(rid) or {}
    if row.get("opens") and not row.get("target"):
        opens = dt.datetime.strptime(row["opens"], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        return opens + dt.timedelta(days=EXPECTED_AFTER_OPENING)
    return since + dt.timedelta(days=EXPECTED_DAYS)


def broken(status, now, dates=None):
    dates = seasons() if dates is None else dates
    out = []
    for rid, f in sorted(status.get("failing", {}).items()):
        since = dt.datetime.strptime(f["since"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if any(e in f.get("error", "") for e in EXPECTED):
            due = max(since + dt.timedelta(days=DAYS), expected_until(rid, since, dates))
        else:
            due = since + dt.timedelta(days=DAYS)
        if now >= due:
            out.append((rid, f["since"][:10], f.get("error", "")))
    return out


if __name__ == "__main__":
    rows = broken(json.load(open(sys.argv[1])), dt.datetime.now(dt.timezone.utc))
    if rows:
        print(f"{len(rows)} lift-status reader(s) have failed for {DAYS}+ days. Each needs its page checked: fix the "
              "entry in `.github/terrain/sources.json` (or the reader in `collect.py`), or drop it.\n")
        for rid, since, err in rows:
            print(f"- **{rid}** since {since}: `{err}`")
