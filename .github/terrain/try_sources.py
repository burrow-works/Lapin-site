"""Read some sources.json entries now and print what each gives, without writing status.json or pushing anything.

    python3 .github/terrain/try_sources.py cataloochee,le-relais     (empty = every entry)

Used to check new readers against the live pages (robots.txt included) before they reach the feed."""
import json, os, sys

import collect

HERE = os.path.dirname(os.path.abspath(__file__))


def main(ids):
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
    print(f"{len(want) - bad}/{len(want)} read")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
