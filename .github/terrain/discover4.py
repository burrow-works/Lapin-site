"""One-off discovery, step 4: what Boyne's printable report looks like (Loon, Sunday River, Sugarloaf)."""
import html, re, urllib.request

UA = "LapinTerrainDiscovery/1.0 (+https://github.com/burrow-works/lapin-site)"
for code in ("lm", "sr", "sl"):
    url = f"https://globalconditionsfeed.azurewebsites.net/{code}/printablereports"
    t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20).read().decode("utf-8", "replace")
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", body)))
    text = re.sub(r"(\s*\|\s*)+", " | ", text)
    print("=====", code, len(t))
    print(text[:2500])
    for m in list(re.finditer(r"lift|trail", text, re.I))[:3]:
        print("  ...", text[max(0, m.start() - 200): m.start() + 300])
    classes = sorted(set(re.findall(r'class="([^"]*(?:open|close|status|lift|trail)[^"]*)"', t, re.I)))[:30]
    print("  classes", classes)
    imgs = sorted(set(re.findall(r'src="([^"]*(?:open|closed|status|icon)[^"]*)"', t, re.I)))[:20]
    print("  imgs", imgs)
