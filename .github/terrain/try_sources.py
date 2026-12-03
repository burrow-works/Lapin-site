"""Read some sources.json entries now and print what each gives, without writing status.json or pushing anything.

    python3 .github/terrain/try_sources.py cataloochee,le-relais     (empty = every entry)

Used to check new readers against the live pages (robots.txt included) before they reach the feed.
"dump:" before the ids also prints the page's text around the reader's start pattern (or its first 1,500 characters),
to see why a reader stopped matching."""
import json, os, re, sys

import collect

HERE = os.path.dirname(os.path.abspath(__file__))


def dump(src):
    if not src.get("url") or not collect.allowed(src["url"]):
        return
    try:
        page = collect.get(src["url"])
    except Exception as e:
        print(f"    fetch failed: {e}")
        return
    text = page if src.get("raw") else collect.boyne_text(page)
    m = re.search(src.get("start") or "Lift", text, re.I)
    at = max(0, m.start() - 300) if m else 0
    print(f"    {len(page)} bytes; start {'found' if m else 'not found'}")
    print("    " + text[at:at + 1500].replace("\n", " "))


def main(ids):
    show = ids.startswith("dump:")
    ids = ids[5:] if show else ids
    sources = json.load(open(os.path.join(HERE, "sources.json")))
    want = [i for i in ids.split(",") if i] or list(sources)
    bad = 0
    for rid in want:
        _, entry, err = collect.run((rid, sources[rid]))
        if entry:
            print(f"{rid}: lifts {entry.get('lifts')} trails {entry.get('trails')} open {entry.get('openLifts')}")
        else:
            bad += 1
            print(f"{rid}: FAILED ({err})")
        if show:
            dump(sources[rid])
    print(f"{len(want) - bad}/{len(want)} read")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
