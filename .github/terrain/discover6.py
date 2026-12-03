"""One-off discovery, step 6 (Lapin, Dec 2026): save the status pages of the bigger pass resorts the feed doesn't read.

For the pass resorts in the US and Canada the terrain feed doesn't cover (900 ft or 6 lifts and up, biggest first),
every candidate page (pages.json's finds, then the usual report paths on the resort's own site) is fetched if its
robots.txt allows it, and up to two pages per resort that mention lifts are saved as they came, scripts included, with
an index of what was tried. The workflow pushes them to the `discovery` branch so readers can be written against the
real pages. Nothing is read where robots.txt says no (or can't be read).
"""
import concurrent.futures as cf
import json, os, re, sys, urllib.parse, urllib.request, urllib.robotparser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"
PATHS = ("/mountain-report", "/snow-report", "/conditions", "/lift-status", "/lifts-trails", "/trail-status",
         "/mountain/conditions", "/the-mountain/mountain-report", "/mountain-conditions", "/snow-report-maps",
         "/lift-and-trail-status", "/mountain-info/mountain-report", "/winter/conditions")


def get(url, limit=1_500_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.geturl(), r.read(limit).decode("utf-8", "replace")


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


def look(r, pages, out):
    rid = r["id"]
    site = (r.get("website") or "").strip()
    cands = [u for u in pages.get(rid, []) if u.startswith("http")]
    if site:
        base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(site))
        cands += [site] + [base + p for p in PATHS]
    seen, saved, log = set(), 0, []
    for u in cands:
        if u in seen or saved >= 2 or len(seen) >= 10:
            continue
        seen.add(u)
        if not allowed(u):
            log.append({"url": u, "robots": "no"})
            if len(log) >= 3 and all(x.get("robots") == "no" for x in log):
                break
            continue
        try:
            final, page = get(u)
        except Exception as e:
            log.append({"url": u, "error": str(e)[:80]})
            continue
        lifts = len(re.findall(r"\blifts?\b", page, re.I))
        entry = {"url": u, "final": final, "bytes": len(page), "lift_words": lifts}
        if lifts >= 3:
            name = f"{rid}__{saved}.html"
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(page)
            entry["saved"] = name
            saved += 1
        log.append(entry)
    return rid, {"name": r["name"], "state": r["state"], "vertical": r.get("verticalFt"), "tried": log}


def main(out):
    os.makedirs(out, exist_ok=True)
    have = set(json.load(open(os.path.join(HERE, "sources.json"))))
    pages = json.load(open(os.path.join(HERE, "pages.json")))
    roster = json.load(open(os.path.join(ROOT, "resorts.json")))["resorts"]
    want = [r for r in roster if r.get("access") and r["country"] in ("US", "CA") and r["id"] not in have
            and not set(r.get("tags") or []) & {"xc", "sightseeing"}
            and ((r.get("verticalFt") or 0) >= 900 or (r.get("lifts") or 0) >= 6)]
    want.sort(key=lambda r: -(r.get("verticalFt") or 0))
    print(len(want), "resorts")
    index = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for rid, info in ex.map(lambda r: look(r, pages, out), want):
            index[rid] = info
            saved = [t["saved"] for t in info["tried"] if "saved" in t]
            no = sum(1 for t in info["tried"] if t.get("robots") == "no")
            print(f"{rid}: saved {len(saved)}, robots-no {no}, tried {len(info['tried'])}")
    with open(os.path.join(out, "index.json"), "w") as f:
        json.dump(index, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "discovery")
