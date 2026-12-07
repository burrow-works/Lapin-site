"""Discovery step 13 (Dec 2026): fetch a short list of candidate addresses and save what each answers, so readers can be
written against real answers in a session that can't reach resort sites itself.

    python3 .github/terrain/discover13.py OUT_DIR

Reads probe.json beside this file: {"urls": [{"id": .., "url": .., "browser": false}], "mtnpowder": [first, last]}.
- Each url is fetched only where robots.txt allows LapinTerrainStatus (the same check as collect.py; a robots.txt
  address itself is always fetched, to quote its rules), saved as it came
  (<n>.txt) with its status, final address and content type in index.json. "browser": true opens it in headless
  Chromium instead and saves the rendered text, the rendered HTML and up to six JSON answers the page's own scripts
  fetched (so a script-built page whose data comes from an address of its own can be read without a browser).
- "mtnpowder": every resortId in that range on the shared MtnPowder feed, with the resort's name and lift count
  (mtnpowder.txt), to see which resorts the shared feed covers.
The workflow pushes OUT_DIR to the `discovery-probe` branch. Nothing here reaches the app.
"""
import asyncio
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect  # noqa: E402

UA_BROWSER = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 "
              + collect.UA)


def fetch(u):
    req = urllib.request.Request(u, headers={"User-Agent": collect.UA, "Accept": "text/html,application/json,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl(), r.headers.get("content-type", ""), r.read(4_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, u, e.headers.get("content-type", ""), e.read(20000).decode("utf-8", "replace")


async def render(browser, u, out, n, entry):
    ctx = await browser.new_context(user_agent=UA_BROWSER, viewport={"width": 1280, "height": 1800})
    page = await ctx.new_page()
    answers = []

    async def keep(resp):
        try:
            if "json" not in resp.headers.get("content-type", "") or len(answers) >= 6:
                return
            body = await resp.text()
            if 50 < len(body) < 3_000_000 and re.search(r"lift|chair|status", body, re.I):
                answers.append((resp.url, body))
        except Exception:  # noqa: BLE001
            pass
    page.on("response", lambda resp: asyncio.ensure_future(keep(resp)))
    try:
        await page.goto(u, wait_until="domcontentloaded", timeout=45000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        await page.wait_for_timeout(3000)
        open(os.path.join(out, f"{n}.txt"), "w").write(await page.inner_text("body"))
        open(os.path.join(out, f"{n}.html"), "w").write(await page.content())
        entry.update(final=page.url, saved=f"{n}.txt")
        for k, (au, body) in enumerate(answers):
            open(os.path.join(out, f"{n}_json{k}.json"), "w").write(body)
            entry.setdefault("json", []).append({"url": au, "saved": f"{n}_json{k}.json", "bytes": len(body)})
    except Exception as e:  # noqa: BLE001
        entry["error"] = str(e)[:200]
    await ctx.close()


async def main(out):
    os.makedirs(out, exist_ok=True)
    spec = json.load(open(os.path.join(HERE, "probe.json")))
    index, browse = [], []
    for n, item in enumerate(spec.get("urls", [])):
        u = item["url"]
        entry = {"id": item.get("id"), "url": u}
        index.append(entry)
        # robots.txt itself is always read (it's where the rules are), so a refusal can be quoted, not guessed.
        if not u.endswith("/robots.txt") and not collect.allowed(u):
            entry["robots"] = "no"
        elif item.get("browser"):
            browse.append((u, n, entry))
        else:
            try:
                st, final, ct, body = fetch(u)
                open(os.path.join(out, f"{n}.txt"), "w").write(body)
                entry.update(status=st, final=final, type=ct, bytes=len(body), saved=f"{n}.txt")
            except Exception as e:  # noqa: BLE001
                entry["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        print(n, item.get("id"), u, {k: v for k, v in entry.items() if k in ("robots", "status", "bytes", "error")},
              flush=True)
    if browse:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            sem = asyncio.Semaphore(4)

            async def one(u, n, entry):
                async with sem:
                    await render(browser, u, out, n, entry)
                    print("rendered", n, u, entry.get("error") or len(entry.get("json", [])), flush=True)
            await asyncio.gather(*(one(*b) for b in browse))
            await browser.close()
    rng = spec.get("mtnpowder")
    if rng:
        lines = []
        for rid in range(rng[0], rng[1] + 1):
            try:
                d = json.loads(collect.get(f"https://www.mtnpowder.com/feed?resortId={rid}"))
                lifts = [l for a in d.get("MountainAreas") or [] for l in a.get("Lifts") or []]
                lines.append(f"{rid}\t{d.get('Name')}\t{len(lifts)} lifts\t"
                             f"{sum(1 for l in lifts if (l.get('StatusEnglish') or '').lower() == 'open')} open")
            except Exception as e:  # noqa: BLE001
                lines.append(f"{rid}\t-\t{type(e).__name__}")
        open(os.path.join(out, "mtnpowder.txt"), "w").write("\n".join(lines) + "\n")
        print("\n".join(lines))
    json.dump(index, open(os.path.join(out, "index.json"), "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
