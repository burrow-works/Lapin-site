"""One-off discovery, step 3: the shared feeds (MtnPowder ids, Boyne's conditions feed)."""
import json, re, sys, urllib.request, urllib.robotparser

UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/html"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(6_000_000).decode("utf-8", "replace")


for host in ("https://www.mtnpowder.com", "https://globalconditionsfeed.azurewebsites.net"):
    rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
    try:
        rp.read(); print("robots", host, rp.can_fetch(UA, host + "/feed?resortId=1"), rp.can_fetch(UA, host + "/lm/x"))
    except Exception as e:
        print("robots", host, "unreadable", e)

# Boyne: every globalconditionsfeed URL on the Boyne resorts' report pages.
for page in ("https://www.loonmtn.com/mountain-report", "https://www.sundayriver.com/mountain-report",
             "https://www.sugarloaf.com/mountain-report", "https://www.pleasantmountain.com/mountain-report",
             "https://www.bigsky.com/mountain-report"):
    try:
        t = get(page)
        urls = sorted(set(re.findall(r"https?://globalconditionsfeed[^\"'\s<>\\]+", t)))
        print("boyne", page, urls[:8])
        for m in re.finditer(r"globalconditionsfeed[^\"']{0,80}", t):
            pass
        js = sorted(set(re.findall(r"<script[^>]+src=[\"']([^\"']+)", t)))
        print("   scripts", [j for j in js if not re.search(r"google|gtm|facebook|cookie|onetrust", j)][:8])
    except Exception as e:
        print("boyne", page, "error", e)

for code in ("lm", "sr", "sl", "pm", "bs"):
    for path in ("", "/lifts", "/trails", "/liftsandtrails", "/conditions", "/printablereports"):
        u = f"https://globalconditionsfeed.azurewebsites.net/{code}{path}"
        try:
            t = get(u)
            print("feed", u, len(t), t[:300].replace("\n", " "))
        except Exception as e:
            print("feed", u, type(e).__name__, str(e)[:60])

# MtnPowder: which ids exist, and the shape of one.
shown = False
for i in range(1, 121):
    try:
        t = get(f"https://www.mtnpowder.com/feed?resortId={i}")
        d = json.loads(t)
        name = d.get("Name") or d.get("ResortName") or ""
        areas = d.get("MountainAreas") or []
        lifts = sum(len(a.get("Lifts") or []) for a in areas)
        trails = sum(len(a.get("Trails") or []) for a in areas)
        print(f"mtnpowder {i} {name!r} areas={len(areas)} lifts={lifts} trails={trails} keys={list(d.keys())[:12]}")
        if not shown and lifts:
            a = next(a for a in areas if a.get("Lifts"))
            print("   area keys", list(a.keys()))
            print("   lift", json.dumps(a["Lifts"][0])[:400])
            if a.get("Trails"):
                print("   trail", json.dumps(a["Trails"][0])[:400])
            shown = True
    except Exception as e:
        if "404" not in str(e):
            print(f"mtnpowder {i} {type(e).__name__} {str(e)[:60]}")
    sys.stdout.flush()
