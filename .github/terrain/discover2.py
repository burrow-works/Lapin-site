"""One-off discovery, step 2: look inside each resort's status page for the data behind it (see discover.py)."""
import concurrent.futures as cf, json, os, re, sys, urllib.request, urllib.robotparser, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(4_000_000).decode("utf-8", "replace")


def allowed(url):
    p = urllib.parse.urlsplit(url)
    rp = urllib.robotparser.RobotFileParser(f"{p.scheme}://{p.netloc}/robots.txt")
    try:
        rp.read(); return rp.can_fetch(UA, url)
    except Exception:
        return True


def keys_with(obj, words, path="", out=None, depth=0):
    out = [] if out is None else out
    if depth > 12 or len(out) > 8:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if any(w in k.lower() for w in words) and isinstance(v, (list, dict)):
                n = len(v)
                sample = json.dumps(v[0] if isinstance(v, list) and v else v)[:300]
                out.append(f"{p} ({type(v).__name__} {n}): {sample}")
            keys_with(v, words, p, out, depth + 1)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            keys_with(v, words, f"{path}[{i}]", out, depth + 1)
    return out


def probe(item):
    rid, urls = item
    lines = []
    for u in urls[:2]:
        try:
            if not allowed(u):
                lines.append(f"robots: {u}"); continue
            t = get(u)
            lines.append(f"page {u} {len(t)}b")
            m = re.search(r"TerrainStatusFeed\s*=\s*(\{.*?\})\s*;\s*\n", t, re.S)
            if m:
                try:
                    d = json.loads(m.group(1))
                    lines.append("  vail keys " + ",".join(d.keys()))
                    for k in ("Lifts", "Trails", "GroomingAreas"):
                        if k in d:
                            v = d[k]; lines.append(f"  vail {k} {len(v)}: {json.dumps(v[0])[:300] if v else ''}")
                except Exception as e:
                    lines.append(f"  vail parse {e}: {m.group(1)[:200]}")
            for mm in re.finditer(r"mtnpowder[^\"'\s<]*|resortId[\"'=: ]+\d+", t, re.I):
                lines.append("  mtnpowder " + mm.group(0)[:120]); break
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
            if m:
                try:
                    lines += ["  next " + s for s in keys_with(json.loads(m.group(1)), ("lift", "trail", "terrain", "run"))[:6]]
                except Exception as e:
                    lines.append(f"  next parse {e}")
            for mm in list(re.finditer(r"<script[^>]+src=[\"']([^\"']*(?:report|lift|trail|terrain|feed|status|conditions)[^\"']*)", t, re.I))[:3]:
                lines.append("  script " + mm.group(1)[:150])
            for mm in list(re.finditer(r"https?://[^\"'\s<>]*(?:api|feed|json)[^\"'\s<>]*(?:lift|trail|report|status|terrain|resort)[^\"'\s<>]*", t, re.I))[:4]:
                lines.append("  api " + mm.group(0)[:150])
            txt = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I))
            txt = re.sub(r"\s+", " ", txt)
            for mm in list(re.finditer(r"lifts?\s+open|trails?\s+open|runs?\s+open|open\s+lifts|open\s+trails", txt, re.I))[:2]:
                lines.append("  text …" + txt[max(0, mm.start() - 80): mm.end() + 80] + "…")
            js = re.findall(r"\{[^{}]{0,200}\"(?:status|Status|isOpen|IsOpen|open)\"\s*:\s*[^{}]{0,200}\}", t)
            if js:
                lines.append(f"  inline-json {len(js)} e.g. {js[0][:250]}")
        except Exception as e:
            lines.append(f"error {u}: {type(e).__name__} {str(e)[:100]}")
    return rid, lines


def main():
    pages = json.load(open(os.path.join(HERE, "pages.json")))
    with cf.ThreadPoolExecutor(8) as ex:
        for rid, lines in ex.map(probe, sorted(pages.items())):
            print(f"== {rid}")
            for l in lines:
                print("   " + l)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
