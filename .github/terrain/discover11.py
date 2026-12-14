"""One-off discovery, step 11 (Dec 2026, Blake: a headless reader "at a lower frequency and only when the resorts are
expected to be open"): open the status pages of the bigger resorts the feed doesn't read yet in headless Chromium and
save what a person would see, to find out which script-built pages a browser reader could use.

    python3 .github/terrain/discover11.py OUT_DIR

Resorts: US and Canada, not in sources.json, on a pass or with five lifts or more, private clubs and cross-country left
out, biggest vertical first, up to LIMIT. Pages: the ones steps 6, 7 and 10 found (discovery, discovery-indy and
discovery-nopass branches' index.json, read from `prev/`), else the resort's site, up to three each, each only where
robots.txt allows LapinTerrainStatus. For each page: the rendered text (<id>__<n>.txt) and up to four JSON answers the
page's own scripts fetched that mention lifts (<id>__<n>_json<k>.json), so a page whose data comes from an address of
its own can later be read without a browser. The workflow pushes OUT_DIR to the `discovery-browser` branch.
"""
import asyncio
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402
from discover7 import PRIVATE  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
LIMIT = 90
STATUSY = re.compile(r"status|report|conditions|lift|trail|terrain|mountain-info", re.I)
UA_BROWSER = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 "
              + collect.UA)


def candidates():
    have = set(json.load(open(os.path.join(HERE, "sources.json"))))
    pages = json.load(open(os.path.join(HERE, "pages.json")))
    roster = json.load(open(os.path.join(ROOT, "resorts.json")))["resorts"]
    found = {}
    for b in ("discovery", "discovery-indy", "discovery-nopass"):
        p = os.path.join("prev", b + ".json")
        if not os.path.exists(p):
            continue
        for rid, info in json.load(open(p)).items():
            for t in info.get("tried", []):
                if t.get("robots") == "no" or t.get("error") or t.get("feed"):
                    continue
                u = t.get("final") or t["url"]
                found.setdefault(rid, [])
                if u not in found[rid]:
                    found[rid].append(u)
    # Dec 14 2026: a second pass skips the resorts an earlier run already opened (prev/discovery-browser.json, that
    # run's index), so it takes the next LIMIT down the list.
    seen = set()
    if os.path.exists(os.path.join("prev", "discovery-browser.json")):
        seen = set(json.load(open(os.path.join("prev", "discovery-browser.json"))))
    want = [r for r in roster if r["country"] in ("US", "CA") and r["id"] not in have | seen and r["id"] not in PRIVATE
            and not set(r.get("tags") or []) & {"xc", "sightseeing"}
            and (r.get("access") or (r.get("lifts") or 0) >= 5)]
    want.sort(key=lambda r: -(r.get("verticalFt") or 0))
    out = []
    for r in want[:LIMIT]:
        urls = found.get(r["id"], []) + [u for u in pages.get(r["id"], []) if u.startswith("http")]
        if r.get("website"):
            urls.append(r["website"])
        site = urllib.parse.urlsplit(r.get("website") or "").netloc.replace("www.", "")
        urls = [u for u in dict.fromkeys(urls) if "error" not in u.lower()
                and (not site or urllib.parse.urlsplit(u).netloc.replace("www.", "") == site)]
        urls = sorted(urls, key=lambda u: 0 if STATUSY.search(u.split("/", 3)[-1]) else 1)[:3]
        out.append((r, urls))
    return out


async def look(browser, r, urls, out, sem):
    rid, log = r["id"], []
    async with sem:
        urls, n = list(urls), -1
        while urls and n < 4:
            u = urls.pop(0)
            if any(e["url"] == u for e in log):
                continue
            n += 1
            if not await asyncio.to_thread(collect.allowed, u):
                log.append({"url": u, "robots": "no"})
                continue
            ctx = await browser.new_context(user_agent=UA_BROWSER, viewport={"width": 1280, "height": 1600})
            page = await ctx.new_page()
            answers = []

            async def keep(resp):
                try:
                    ct = resp.headers.get("content-type", "")
                    if "json" not in ct or len(answers) >= 4:
                        return
                    body = await resp.text()
                    if 50 < len(body) < 3_000_000 and re.search(r"lift|chair", body, re.I):
                        answers.append((resp.url, body))
                except Exception:  # noqa: BLE001
                    pass
            page.on("response", lambda resp: asyncio.ensure_future(keep(resp)))
            entry = {"url": u}
            try:
                await page.goto(u, wait_until="domcontentloaded", timeout=30000)
                try:
                    await page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                await page.wait_for_timeout(2500)
                text = await page.inner_text("body")
                if n < 2:   # a status page linked from this one (a home page, usually), same site
                    host = urllib.parse.urlsplit(page.url).netloc
                    links = await page.eval_on_selector_all(
                        "a[href]", "as => as.map(a => [a.href, (a.innerText || '').trim().slice(0, 60)])")
                    for href, label in links:
                        if (urllib.parse.urlsplit(href).netloc == host and href.split("#")[0] not in urls
                                and re.search(r"lift|snow.?report|mountain.?report|conditions|terrain|trail.?status",
                                              href + " " + label, re.I)
                                and not re.search(r"bike|summer|webcam|ticket|lesson|camp|pass", href, re.I)):
                            urls.append(href.split("#")[0])
                            if len(urls) >= 2:
                                break
                entry.update(final=page.url, chars=len(text),
                             lift_words=len(re.findall(r"\blifts?\b|\bchairs?\b|\bchairlifts?\b", text, re.I)),
                             status_words=len(re.findall(r"\b(?:open|closed|on hold)\b", text, re.I)))
                name = f"{rid}__{n}.txt"
                open(os.path.join(out, name), "w").write(text)
                entry["saved"] = name
                for k, (au, body) in enumerate(answers):
                    jn = f"{rid}__{n}_json{k}.json"
                    open(os.path.join(out, jn), "w").write(body)
                    entry.setdefault("json", []).append({"url": au, "saved": jn, "bytes": len(body)})
            except Exception as e:  # noqa: BLE001
                entry["error"] = str(e)[:160]
            await ctx.close()
            log.append(entry)
    print(rid, [(e.get("lift_words"), e.get("status_words"), len(e.get("json", []))) for e in log], flush=True)
    return rid, {"name": r["name"], "state": r["state"], "lifts": r.get("lifts"),
                 "passes": sorted({a["passId"] for a in r.get("access") or []}), "tried": log}


async def main(out):
    from playwright.async_api import async_playwright
    os.makedirs(out, exist_ok=True)
    cands = candidates()
    print(len(cands), "resorts")
    sem = asyncio.Semaphore(6)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        done = await asyncio.gather(*(look(browser, r, u, out, sem) for r, u in cands))
        await browser.close()
    json.dump(dict(done), open(os.path.join(out, "index.json"), "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
