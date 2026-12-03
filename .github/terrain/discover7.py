"""One-off discovery, step 7 (Dec 2026, Blake: "More Indy"): save the status pages of every Indy downhill resort in the
US and Canada the feed doesn't read yet, any size (step 6 only saved the bigger hills).

As step 6: each candidate page (pages.json's finds, the resort's site, the usual report paths) is fetched only where
robots.txt allows it, and up to two pages that mention lifts are saved as they came. New here: a saved page's iframes
and script-loaded feeds that look like a status widget (an embed, a feed, a .json, an /api/ address on any host) are
fetched too, under the same robots.txt rule, and saved as <id>__feed<N>, because many small hills draw their lift
list from a widget service rather than their own page. The workflow pushes them to the `discovery-indy` branch.
"""
import concurrent.futures as cf
import html
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from discover6 import PATHS, allowed, get  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
# Step 10 (Blake, 3 Dec 2026: "pick up the popular non pass ones"): the same search for resorts on no pass.
NOPASS = os.environ.get("PT_NOPASS") == "1"     # the popular ones: five lifts or more
PRIVATE = {"yellowstone-club", "wasatch-peaks-ranch", "the-hermitage-club-at-haystack-mountain", "georgian-peaks-club",
           "craigleith-ski-club", "alpine-ski-club", "osler-bluff-ski-club", "windham-mountain-club"}
EMBED = re.compile(r"""(?:src|data-src|href)\s*=\s*["']([^"']+)["']|["'](https?://[^"'\s]+)["']""", re.I)
FEEDY = re.compile(r"embed|widget|feed|report|status|conditions|lifts?|trails?|\.json|/api/", re.I)
SKIP = re.compile(r"\.(?:png|jpe?g|gif|svg|webp|ico|css|woff2?|ttf|mp4|pdf)(?:\?|$)|google|facebook|youtube|instagram|"
                  r"twitter|vimeo|doubleclick|gtag|recaptcha|hotjar|klaviyo|/feed/?$|comments/feed|oembed|wp-content|"
                  r"fonts\.|cookie|chargerback|camstreamer|opensnow\.com/forecast|tiktok|pinterest|linkedin", re.I)


def feeds(page, base, own_host):
    found = []
    for a, b in EMBED.findall(page):
        u = html.unescape((a or b).strip())
        if not u or u.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        u = urllib.parse.urljoin(base, u)
        if not u.startswith("http") or SKIP.search(u) or not FEEDY.search(u):
            continue
        host = urllib.parse.urlsplit(u).netloc
        # On the resort's own site only data addresses count (its report pages are already tried by path).
        if host == own_host and not re.search(r"\.json|/api/|embed|widget", u, re.I):
            continue
        if u not in found:
            found.append(u)
    return found[:6]


def look(r, pages, out):
    rid = r["id"]
    site = (r.get("website") or "").strip()
    cands = [u for u in pages.get(rid, []) if u.startswith("http")]
    if site:
        base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(site))
        cands += [site] + [base + p for p in PATHS]
    seen, saved, nfeed, log = set(), 0, 0, []
    queue = list(cands)
    while queue:
        u = queue.pop(0)
        is_feed = u.startswith("FEED:")
        u = u[5:] if is_feed else u
        if u in seen or len(seen) >= 14 or (not is_feed and saved >= 2) or (is_feed and nfeed >= 4):
            continue
        seen.add(u)
        if not allowed(u):
            log.append({"url": u, "robots": "no"})
            if not is_feed and len(log) >= 3 and all(x.get("robots") == "no" for x in log):
                break
            continue
        try:
            final, page = get(u)
        except Exception as e:
            log.append({"url": u, "error": str(e)[:80]})
            continue
        lifts = len(re.findall(r"\blifts?\b|\bchairs?\b", page, re.I))
        entry = {"url": u, "final": final, "bytes": len(page), "lift_words": lifts}
        if is_feed and (lifts >= 1 or re.search(r"\bopen\b", page, re.I)):
            name = f"{rid}__feed{nfeed}.html"
            nfeed += 1
        elif not is_feed and lifts >= 3:
            name = f"{rid}__{saved}.html"
            saved += 1
            own = urllib.parse.urlsplit(final).netloc
            queue[0:0] = ["FEED:" + f for f in feeds(page, final, own)]
        else:
            name = None
        if name:
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(page)
            entry["saved"] = name
        if is_feed:
            entry["feed"] = True
        log.append(entry)
    return rid, {"name": r["name"], "state": r["state"], "lifts": r.get("lifts"), "tried": log}


def main(out):
    os.makedirs(out, exist_ok=True)
    have = set(json.load(open(os.path.join(HERE, "sources.json"))))
    pages = json.load(open(os.path.join(HERE, "pages.json")))
    roster = json.load(open(os.path.join(ROOT, "resorts.json")))["resorts"]
    want = [r for r in roster if r["country"] in ("US", "CA") and r["id"] not in have
            and (not r.get("access") if NOPASS else any(a["passId"].startswith("indy") for a in r.get("access") or []))
            and not set(r.get("tags") or []) & {"xc", "sightseeing"} and (r.get("lifts") or 0) >= (5 if NOPASS else 1)
            and r["id"] not in PRIVATE]
    want.sort(key=lambda r: -(r.get("verticalFt") or 0))
    print(len(want), "resorts")
    index = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for rid, info in ex.map(lambda r: look(r, pages, out), want):
            index[rid] = info
            saved = [t["saved"] for t in info["tried"] if "saved" in t]
            no = sum(1 for t in info["tried"] if t.get("robots") == "no")
            print(f"{rid}: saved {saved}, robots-no {no}, tried {len(info['tried'])}")
    with open(os.path.join(out, "index.json"), "w") as f:
        json.dump(index, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ("discovery-nopass" if NOPASS else "discovery-indy"))
