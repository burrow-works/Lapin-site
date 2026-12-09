"""Discovery step 14 (Dec 2026): try many candidate addresses on the shared status providers and save a short summary of
each answer, not the whole page, so a session that can't reach resort sites can see which guesses are real feeds.

    python3 .github/terrain/discover14.py OUT_DIR [ROUND]

Reads enum.json beside this file (enum-ROUND.json with a ROUND, pushed to discovery-enum-ROUND): {"jobs": [{"id": .., "provider": .., "url": .., "save": false}], "mtnpowder": [a, b]}.
- Each url is fetched only where robots.txt allows LapinTerrainStatus (collect.allowed, the same check the collector
  makes). One host at a time per thread, a short pause between requests to the same host.
- summary.json: per job its status, final address, content type, size, the page title, the counts the `counts`
  reader finds, and for JSON the top-level keys and (Intermaps' shape) lifts and slopes with how many are open.
- The first three answers per provider that look real, and jobs with "save": true (at most two 200 answers per id),
  are kept whole (<n>.txt).
- "mtnpowder": every resortId in that range on the shared MtnPowder feed (name, lifts, open), as step 13 does.
The workflow pushes OUT_DIR to the `discovery-enum` branch. Nothing here reaches the app.
"""
import collections
import concurrent.futures as cf
import html
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402

PAUSE = 0.35



def unzip(body):
    """Some feeds send gzip whether or not it was asked for (yukiyama's)."""
    if body[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(body)
        except (OSError, EOFError):
            pass
    return body

def fetch(u):
    req = urllib.request.Request(u, headers={"User-Agent": collect.UA, "Accept": "text/html,application/json,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl(), r.headers.get("content-type", ""), unzip(r.read(6_000_000)).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read(20000).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            body = ""
        return e.code, u, e.headers.get("content-type", "") if e.headers else "", body


def text_of(page):
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def summarise(body, ctype):
    out = {}
    t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    if t:
        out["title"] = re.sub(r"\s+", " ", html.unescape(t.group(1))).strip()[:120]
    js = None
    if "json" in ctype or body[:1] in "[{":
        try:
            js = json.loads(body)
        except Exception:  # noqa: BLE001
            js = None
    if isinstance(js, dict):
        out["keys"] = list(js)[:15]
        for k in ("lifts", "slopes"):
            v = js.get(k)
            if isinstance(v, list):
                st = collections.Counter(str((x or {}).get("status")) for x in v if isinstance(x, dict))
                out[k] = [len(v), dict(st)]
                if v and isinstance(v[0], dict):
                    out[k + "_first"] = str(((v[0].get("popup") or {}).get("title")) or v[0].get("name") or "")[:80]
        for k in ("Name", "name", "title", "resort", "station"):
            if isinstance(js.get(k), str):
                out["name"] = js[k][:80]
    elif isinstance(js, list):
        out["list"] = len(js)
        if js and isinstance(js[0], dict):
            out["keys"] = list(js[0])[:15]
    else:
        text = text_of(body)
        lifts, trails = collect.read_counts(text)
        if lifts or trails:
            out["counts"] = [lifts, trails]
        m = re.search(r"Lifts \((\d+) from (\d+)", text)
        if m:
            out["infosnow"] = [int(m.group(1)), int(m.group(2))]
        out["snippet"] = text[:160]
        for k in ("lp_runway_trail_", "POI_info", "liftStatus", "TerrainStatusFeed", "mtnpowder", "intermaps"):
            n = body.count(k)
            if n:
                out.setdefault("marks", {})[k] = n
    return out


def looks_real(e):
    if e.get("status") != 200:
        return False
    return bool(e.get("lifts") and e["lifts"][0]) or bool(e.get("infosnow")) or bool(e.get("counts")) \
        or bool(e.get("marks")) or bool(e.get("list"))


def run_host(jobs, out, saved, lock):
    for n, job, entry in jobs:
        u = job["url"]
        if not collect.allowed(u):
            entry["robots"] = "no"
            continue
        try:
            st, final, ct, body = fetch(u)
            entry.update(status=st, final=final, type=ct.split(";")[0], bytes=len(body))
            entry.update(summarise(body, ct))
            with lock:
                # "save": kept whole, at most two answers per id (200s only); else the first three real ones a provider
                if job.get("save"):
                    keep = st == 200 and saved[("id", job.get("id"))] < 2
                    if keep:
                        saved[("id", job.get("id"))] += 1
                else:
                    keep = looks_real(entry) and saved[job.get("provider")] < 3
                    if keep:
                        saved[job.get("provider")] += 1
            if keep:
                open(os.path.join(out, f"{n}.txt"), "w").write(body)
                entry["saved"] = f"{n}.txt"
        except Exception as e:  # noqa: BLE001
            entry["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        time.sleep(PAUSE)


def main(out, round_=""):
    os.makedirs(out, exist_ok=True)
    spec = json.load(open(os.path.join(HERE, f"enum-{round_}.json" if round_ else "enum.json")))
    index, by_host = [], collections.defaultdict(list)
    for n, job in enumerate(spec.get("jobs", [])):
        entry = {"id": job.get("id"), "provider": job.get("provider"), "url": job["url"]}
        index.append(entry)
        by_host[urllib.parse.urlsplit(job["url"]).netloc].append((n, job, entry))
    saved, lock = collections.Counter(), __import__("threading").Lock()
    started = time.time()
    with cf.ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda h: run_host(by_host[h], out, saved, lock), list(by_host)))
    print(f"{len(index)} addresses on {len(by_host)} hosts in {time.time() - started:.0f} s", flush=True)
    rng = spec.get("mtnpowder")
    if rng:
        lines = []
        for rid in range(rng[0], rng[1] + 1):
            try:
                d = json.loads(collect.get(f"https://www.mtnpowder.com/feed?resortId={rid}"))
                lifts = [x for a in d.get("MountainAreas") or [] for x in a.get("Lifts") or []]
                trails = [x for a in d.get("MountainAreas") or [] for x in a.get("Trails") or []]
                lines.append(f"{rid}\t{d.get('Name')}\t{len(lifts)} lifts\t{len(trails)} trails\t"
                             f"{sum(1 for x in lifts if (x.get('StatusEnglish') or '').lower() == 'open')} open\t"
                             f"{d.get('Latitude')},{d.get('Longitude')}")
            except Exception as e:  # noqa: BLE001
                lines.append(f"{rid}\t-\t{type(e).__name__}")
            time.sleep(0.1)
        open(os.path.join(out, "mtnpowder.txt"), "w").write("\n".join(lines) + "\n")
    json.dump(index, open(os.path.join(out, "summary.json"), "w"), indent=1, ensure_ascii=False)
    real = [e for e in index if looks_real(e)]
    print(f"{len(real)} look real:", flush=True)
    for e in real:
        print(" ", e["id"], e["url"], {k: e[k] for k in ("lifts", "infosnow", "counts", "title") if k in e})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
