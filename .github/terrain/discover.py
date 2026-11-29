"""One-off discovery for Lapin's open-terrain feed (0.120): how does each resort publish lift and trail status?

Fetches each North American pass resort's home page, follows the links that look like a lift/terrain/snow report,
and prints which known status-feed signatures appear. Nothing is saved; the log is what a person reads.
Polite: robots.txt honoured, at most 3 requests per site, identifying User-Agent, 20 s timeouts.
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import urllib.robotparser

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"
LINK = re.compile(r"""href=["']([^"'#]+)["']""", re.I)
REPORTY = re.compile(r"(lift|terrain|trail)s?[-_/]?(and[-_])?(lift[-_])?(status|report)|mountain[-_]?report|snow[-_]?report|conditions", re.I)
SIGNS = {
    "vail_feed": re.compile(r"TerrainStatusFeed"),
    "mtnpowder": re.compile(r"mtnpowder\.com[^\"' ]*", re.I),
    "mtnpowder_id": re.compile(r"resortId[\"'=: ]+(\d+)", re.I),
    "skiresort_widget": re.compile(r"skiresort\.info|snocountry", re.I),
    "next_data": re.compile(r"__NEXT_DATA__"),
    "boyne": re.compile(r"boyne[a-z]*\.com/[^\"' ]*(lift|trail|report)[^\"' ]*", re.I),
    "json_url": re.compile(r"https?://[^\"' ]+?(?:lift|trail|terrain|report|status)[^\"' ]*?\.json[^\"' ]*", re.I),
    "api_url": re.compile(r"https?://api\.[^\"' ]+", re.I),
    "lift_open_text": re.compile(r"\b\d{1,2}\s*(?:/|of)\s*\d{1,2}\s*lifts?\b|\blifts?\s+open\b", re.I),
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.geturl(), r.read(3_000_000).decode("utf-8", "replace")


def allowed(url):
    p = urllib.parse.urlsplit(url)
    rp = urllib.robotparser.RobotFileParser(f"{p.scheme}://{p.netloc}/robots.txt")
    try:
        rp.read()
        return rp.can_fetch(UA, url)
    except Exception:
        return True


def look(text):
    out = {}
    for k, rx in SIGNS.items():
        hits = sorted({m.group(0)[:140] for m in rx.finditer(text)})
        if hits:
            out[k] = hits[:3]
    return out


def probe(r):
    rid, home = r["id"], r["website"]
    lines = []
    try:
        if not allowed(home):
            return rid, ["robots: home disallowed"]
        final, page = get(home)
        found = look(page)
        if found:
            lines.append(f"home {final}: {json.dumps(found)}")
        links = []
        for m in LINK.finditer(page):
            u = urllib.parse.urljoin(final, m.group(1))
            if REPORTY.search(u) and urllib.parse.urlsplit(u).netloc.endswith(urllib.parse.urlsplit(final).netloc.split(".", 1)[-1]):
                if u not in links:
                    links.append(u)
        links.sort(key=lambda u: (0 if re.search(r"lift|terrain|trail", u, re.I) else 1, len(u)))
        lines.append("links: " + " ".join(links[:6]))
        for u in links[:2]:
            if not allowed(u):
                lines.append(f"robots: {u} disallowed")
                continue
            f2, p2 = get(u)
            lines.append(f"page {f2} ({len(p2)} b): {json.dumps(look(p2))}")
    except Exception as e:
        lines.append(f"error {type(e).__name__}: {str(e)[:120]}")
    return rid, lines


def main():
    roster = json.load(open(os.path.join(ROOT, "resorts.json")))["resorts"]
    states = set(sys.argv[1].split(",")) if len(sys.argv) > 1 and sys.argv[1] else None
    todo = [r for r in roster if r.get("access") and r.get("website") and r.get("country") in ("US", "CA")
            and (states is None or r.get("state") in states)]
    print(f"{len(todo)} resorts")
    with cf.ThreadPoolExecutor(8) as ex:
        for rid, lines in ex.map(probe, todo):
            print(f"== {rid}")
            for l in lines:
                print("   " + l)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
