"""Readers that have been failing for a while (Dec 2026): each one is written for one resort's page and breaks when
the resort redesigns it. Prints a Markdown list of sources that have failed without a break for DAYS or more, leaving
out the expected ones (a Vail feed with no lifts before the resort opens). Empty output means nothing to report.

    python3 .github/terrain/alert.py out/status.json
"""
import datetime as dt, json, sys

DAYS = 2
# A Vail feed lists no lifts before its resort opens; past this many days it may mean the feed changed instead.
EXPECTED, EXPECTED_DAYS = ("feed lists no lifts yet",), 10


def broken(status, now):
    out = []
    for rid, f in sorted(status.get("failing", {}).items()):
        days = EXPECTED_DAYS if any(e in f.get("error", "") for e in EXPECTED) else DAYS
        since = dt.datetime.strptime(f["since"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if now - since >= dt.timedelta(days=days):
            out.append((rid, f["since"][:10], f.get("error", "")))
    return out


if __name__ == "__main__":
    rows = broken(json.load(open(sys.argv[1])), dt.datetime.now(dt.timezone.utc))
    if rows:
        print(f"{len(rows)} lift-status reader(s) have failed for {DAYS}+ days. Each needs its page checked: fix the "
              "entry in `.github/terrain/sources.json` (or the reader in `collect.py`), or drop it.\n")
        for rid, since, err in rows:
            print(f"- **{rid}** since {since}: `{err}`")
