"""Lapin: read the lift status pages that only a browser can read (Dec 2026).

Some resorts build their status page with script: the page's HTML holds no lift list until a browser runs it. Entries
in sources.json with "browser": true are read here, in headless Chromium, instead of by collect.py: the page is
opened, the script left to run, and the rendered page handed to the entry's usual reader (rows, counts, ...).

Once an hour, November to April, and for each resort only in its lift hours ("hours" in the entry, local time from
its longitude, default 7 to 18): a resort that is closed isn't opened. Each reading is saved with the time it was
made in browser.json on the `terrain-browser` branch; collect.py, every 30 minutes, uses the last one (for a day and
a half) and shows its time, so the app can say how old it is. robots.txt is honoured, as in collect.py.

    python3 browse.py out            read the resorts in their lift hours, write out/browser.json
    python3 browse.py --due          print how many are in their lift hours now (0: nothing to do)
    python3 browse.py out ids        read these now, whatever the hour (to try a new entry)
"""
import asyncio
import datetime as dt
import json
import os
import sys

import collect

HERE = os.path.dirname(os.path.abspath(__file__))
HOURS = (7, 18)
CHROME = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 "
          + collect.UA)


def local_hour(now, lon):
    return (now + dt.timedelta(hours=round(lon / 15))).hour


def due(sources, roster, now):
    """The browser entries whose lift hours include this hour, local time."""
    out = []
    for rid, src in sorted(sources.items()):
        if not src.get("browser"):
            continue
        start, end = src.get("hours") or HOURS
        if start <= local_hour(now, roster.get(rid, {}).get("lon", -75)) < end:
            out.append(rid)
    return out


async def render(browser, url):
    page = await browser.new_page(user_agent=CHROME, viewport={"width": 1280, "height": 1800})
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass                         # pages that keep polling never go idle; take what has drawn
        await page.wait_for_timeout(2500)
        return await page.content()
    finally:
        await page.close()


def read(src, page):
    """The entry's own reader, on the rendered page instead of a download."""
    fetch = collect.get
    collect.get = lambda url: page
    try:
        entry = collect.skiing_lifts(collect.add_runs(collect.add_also(collect.KINDS[src["kind"]](src), src), src), src)
    finally:
        collect.get = fetch
    entry = {k: v for k, v in entry.items() if v is not None}
    entry["kind"] = src["kind"]
    entry["browser"] = True
    entry["at"] = entry.pop("reported", None) or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return entry


def dump(rid, src, page):
    """To fix a reader: print the rendered page's text around where the reader looks (terrain-discover step 12)."""
    import re
    body = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
    text = collect.boyne_text(page)
    print(f"---- {rid}: {len(page)} bytes rendered")
    m = re.search(src["start"], text, re.I) if src.get("start") else None
    if m:
        print(text[max(0, m.start() - 200):m.start() + 2500])
    else:
        if src.get("start"):
            print("(start not found)")
        for k, m in enumerate(re.finditer(r"lifts?|chairs?|trails?|runs?", flat, re.I)):
            if k >= 15:
                break
            print("  ..." + flat[max(0, m.start() - 90):m.end() + 90])
    print("----")


async def read_all(ids, sources, prev):
    from playwright.async_api import async_playwright
    readings = dict(prev.get("readings") or {})
    failing = dict(prev.get("failing") or {})
    now = dt.datetime.now(dt.timezone.utc)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for rid in ids:
            src = sources[rid]
            try:
                if not collect.allowed(src["url"]):
                    raise ValueError("robots.txt disallows")
                page = await render(browser, src["url"])
                if os.environ.get("BROWSE_DUMP"):
                    dump(rid, src, page)
                entry = read(src, page)
                readings[rid] = entry
                failing.pop(rid, None)
                print(f"  {rid}: lifts {entry.get('lifts')} trails {entry.get('trails')}")
            except Exception as e:
                err = f"{type(e).__name__}: {str(e)[:120]}"
                failing[rid] = collect.failing_entry(failing.get(rid), err, now)
                print(f"  {rid}: FAILED ({err})")
        await browser.close()
    # Entries no longer in sources.json drop out.
    readings = {k: v for k, v in readings.items() if sources.get(k, {}).get("browser")}
    failing = {k: v for k, v in failing.items() if sources.get(k, {}).get("browser")}
    return {"format": collect.FORMAT, "asOf": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "readings": readings,
            "failing": failing}


def main(args):
    sources = json.load(open(os.path.join(HERE, "sources.json")))
    roster = {r["id"]: r for r in json.load(open(os.path.join(HERE, "..", "..", "resorts.json")))["resorts"]}
    now = dt.datetime.now(dt.timezone.utc)
    if args[:1] == ["--due"]:
        print(len(due(sources, roster, now)))
        return
    out_dir = args[0] if args else "out"
    ids = [i for i in args[1].split(",") if i] if len(args) > 1 else due(sources, roster, now)
    try:
        prev = json.loads(collect.get(collect.BROWSER))
    except Exception:
        prev = {}
    result = asyncio.run(read_all(ids, sources, prev))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "browser.json"), "w") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(ids)} read this hour; {len(result['readings'])} readings kept, {len(result['failing'])} failing")


if __name__ == "__main__":
    main(sys.argv[1:])
