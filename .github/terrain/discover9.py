"""One-off discovery, step 9 (Dec 2026, Blake: "is there more that can be added? ... just want to get the easy ones done"):
save a few addresses found in the step 6 pages, and list what the two shared feeds the reader already uses can give.

    python3 .github/terrain/discover9.py OUT_DIR

1. Each address in URLS is fetched only where robots.txt allows it and saved as it came (<n>.html), with index.json.
2. mtnpowder.com: resortId 1-150, each answer's resort name and lift count (feeds.txt; nothing else kept).
3. The Boyne report service: a list of guessed two- and three-letter codes, each report's first words (feeds.txt), so
   a code that falls back to another resort's report shows as that resort.
The workflow pushes OUT_DIR to the `discovery-9` branch.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from discover6 import allowed, get  # noqa: E402
import collect  # noqa: E402

URLS = [
    # Resorts of the Canadian Rockies: the snow report says its numbers come from /refresh/refresh.php
    "https://kickinghorseresort.com/refresh/refresh.php",
    "https://kickinghorseresort.com/conditions/lift-status/",
    "https://skifernie.com/refresh/refresh.php",
    "https://skifernie.com/conditions/lift-status/",
    "https://skikimberley.com/refresh/refresh.php",
    "https://skinakiska.com/refresh/refresh.php",
    "https://ski-stoneham.com/refresh/refresh.php",
    "https://mont-sainte-anne.com/refresh/refresh.php",
    "https://mont-sainte-anne.com/en/alpine-skiing-snow-conditions/",
    # Others named in their own pages
    "https://skiwhitepass.com/fragments/conditions-widget",
    "https://skiwhitepass.com/fragments/conditions-snapshot",
    "https://www.canaanresort.com/trail-report",
    "https://www.camelbackresort.com/snow-report-conditions",
    "https://tyrolbasin.com/slope-report/",
    "https://www.highlandsharborsprings.com/mountain-report",
    "https://www.bigskyresort.com/current-conditions",
    "https://middleburysnowbowl.com/conditions/feed/",
    # Second run: the two Boyne reports added to sources.json, to see their lift icons
    "https://globalconditionsfeed.azurewebsites.net/bm/printablereports",
    "https://globalconditionsfeed.azurewebsites.net/br/printablereports",
]
SCAN_FEEDS = False          # the first run listed them (feeds.txt there); nothing new on mtnpowder
BOYNE = "bm bh hi hs hh br bri bs bsr bsk cy cyp cm ss sq snq sum ts gb gv".split()


def main(out):
    os.makedirs(out, exist_ok=True)
    index = []
    for n, u in enumerate(URLS):
        row = {"url": u}
        try:
            if not allowed(u):
                row["robots"] = "no"
            else:
                final, page = get(u)
                open(os.path.join(out, f"{n}.html"), "w").write(page)
                row.update(saved=f"{n}.html", final=final, bytes=len(page))
        except Exception as e:  # noqa: BLE001
            row["error"] = str(e)[:200]
        print(row)
        index.append(row)
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)

    if not SCAN_FEEDS:
        return
    lines = []
    probe = "https://www.mtnpowder.com/feed?resortId=1"
    if allowed(probe):
        for rid in range(1, 151):
            try:
                d = json.loads(get(f"https://www.mtnpowder.com/feed?resortId={rid}")[1])
            except Exception as e:  # noqa: BLE001
                lines.append(f"mtnpowder {rid}: {str(e)[:80]}")
                continue
            lifts = sum(len(a.get("Lifts") or []) for a in d.get("MountainAreas") or [])
            name = d.get("Name") or d.get("ResortName") or (d.get("Resort") or {}).get("Name") if isinstance(d, dict) else None
            lines.append(f"mtnpowder {rid}: {name!r} lifts {lifts} keys {sorted(d)[:8] if isinstance(d, dict) else type(d)}")
    else:
        lines.append("mtnpowder: robots.txt refuses")
    for code in BOYNE:
        u = f"https://globalconditionsfeed.azurewebsites.net/{code}/printablereports"
        try:
            if not allowed(u):
                lines.append(f"boyne {code}: robots.txt refuses")
                continue
            page = get(u)[1]
            text = re.sub(r"\s+", " ", collect.boyne_text(page))
            lifts, trails, at = collect.boyne_read(collect.boyne_text(page))
            lines.append(f"boyne {code}: lifts {lifts} trails {trails} at {at} | {text[:160]}")
        except Exception as e:  # noqa: BLE001
            lines.append(f"boyne {code}: {str(e)[:80]}")
    open(os.path.join(out, "feeds.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
