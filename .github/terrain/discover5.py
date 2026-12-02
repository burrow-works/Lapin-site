"""One-off discovery, step 5 (Lapin 0.123.1, Dec 2026): the Northeast pass resorts the feed doesn't read yet.

For each, every candidate status page (pages.json's finds plus the usual paths on the resort's own site) is fetched
if robots.txt allows, and the log says whether collect.py's `counts` reader finds "N of M" lifts and trails, what
open-only counts it carries, and which data feeds the page points at (MtnPowder ids, Boyne's printable report, other
JSON). Boyne's Sugarloaf and Pleasant Mountain reports give "OPEN LIFTS | 3" with no total, so their lift rows are
dumped to see whether the total can be counted from the list.
"""
import json, os, re, sys, urllib.parse, urllib.request, urllib.robotparser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402

UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"
ROOT = os.path.dirname(os.path.dirname(HERE))
NE = {"VT", "NH", "ME", "MA", "NY", "CT", "RI", "PA", "NJ"}
PATHS = ("/snow-report", "/mountain-report", "/conditions", "/snow-report-maps", "/lift-trail-status",
         "/mountain/conditions/", "/mountain/snow-report", "/trail-status", "/lift-status", "/the-mountain/snow-report",
         "/mountain-conditions", "/winter/mountain-conditions", "/snowreport", "/report")


def get(url, limit=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(limit).decode("utf-8", "replace")


robots = {}


def allowed(url):
    p = urllib.parse.urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in robots:
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None
        robots[host] = rp
    rp = robots[host]
    return rp is not None and not rp.disallow_all and rp.can_fetch(UA, url)


def text_of(page):
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def look(rid, url):
    if not allowed(url):
        print(f"  {url} robots: no")
        return False
    try:
        page = get(url)
    except Exception as e:
        print(f"  {url} failed: {str(e)[:80]}")
        return False
    text = text_of(page)
    lifts, trails = collect.read_counts(text)
    feeds = sorted(set(re.findall(r"https?://[^\"'\s<>\\]*(?:mtnpowder|globalconditionsfeed|feeds?\.|/api/|\.json)[^\"'\s<>\\]*", page)))[:6]
    ids = sorted(set(re.findall(r"resortId[\"'=:\s]+(\d+)", page)))[:4]
    opens = re.findall(r"(?:open\s+(?:lifts|trails)|(?:lifts|trails)\s+open)\s*:?\s*\|?\s*(\d+)", text, re.I)[:4]
    near = [text[max(0, m.start() - 60): m.start() + 80] for m in re.finditer(r"\blifts?\b", text, re.I)][:2]
    print(f"  {url} {len(page)}B counts lifts={lifts} trails={trails} openonly={opens} ids={ids}")
    good = bool(lifts or trails)
    for f in feeds:
        print(f"    feed {f[:160]}")
    if not good:
        for n in near:
            print(f"    ...{n}")
    return good


def boyne_rows(code):
    url = f"https://globalconditionsfeed.azurewebsites.net/{code}/printablereports"
    try:
        page = get(url)
    except Exception as e:
        print("boyne", code, "failed", e)
        return
    # Each lift row: a name and a status icon. Show the markup around the first few icons and count them.
    icons = re.findall(r'<img[^>]+src="([^"]*(?:open|closed|hold|standby|scheduled)[^"]*)"', page, re.I)
    print("boyne", code, len(page), "status icons", len(icons))
    from collections import Counter
    print("  icon kinds", Counter(os.path.basename(i).lower() for i in icons).most_common(8))
    i = page.lower().find("lift schedule")
    print("  around lift schedule:", re.sub(r"\s+", " ", page[i:i + 1500]) if i >= 0 else "none")


def main():
    roster = json.load(open(os.path.join(ROOT, "resorts.json")))["resorts"]
    have = set(json.load(open(os.path.join(HERE, "sources.json"))))
    pages = json.load(open(os.path.join(HERE, "pages.json")))
    want = [r for r in roster if r.get("access") and r["country"] in ("US", "CA") and r["state"] in NE
            and r["id"] not in have and "alpine" in (r.get("tags") or []) and (r.get("lifts") or 0) >= 2]
    want.sort(key=lambda r: -(r.get("verticalFt") or 0))
    print(len(want), "Northeast pass resorts to look at")
    for r in want:
        site = (r.get("website") or "").rstrip("/")
        cands = [u for u in pages.get(r["id"], []) if u.startswith("http")]
        if site:
            base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(site))
            cands += [base + p for p in PATHS]
        seen = set()
        print(f"== {r['id']} ({r['name']}, {r['state']}, {r.get('lifts')} lifts)")
        tried = 0
        for u in cands:
            if u in seen or tried >= 6:
                continue
            seen.add(u)
            tried += 1
            if look(r["id"], u):
                break
    for code in ("sl", "pm"):
        boyne_rows(code)


if __name__ == "__main__":
    main()
