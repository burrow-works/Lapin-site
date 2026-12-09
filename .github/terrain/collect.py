"""Lapin open-terrain collector (0.120; runs in GitHub Actions every 30 minutes in season, no AI, no keys).

For each resort in sources.json, read how many lifts and trails are open today from the resort's own published
status and write status.json, which the app downloads. Three kinds of source, found by discover*.py:

  vail       the resort's lift-and-terrain page embeds FR.TerrainStatusFeed (lifts with Status, trails with IsOpen)
  mtnpowder  the MtnPowder feed the resort's own report page loads (www.mtnpowder.com/feed?resortId=N)
  counts     the report page prints "Lifts Open 4 of 9" / "Open Trails 12/60": the two numbers only
  json       the resort's own JSON feed that its status page loads: a list of lifts with a name and a status
  (and boyne, open_lifts, rows, alta, rcr for single sites and templates; see KINDS)

An entry with "browser": true is a page built by script: browse.py reads it in headless Chromium, hourly in the
resort's lift hours, and saves the reading on the terrain-browser branch; this script uses the last reading.

Nothing is guessed: a page that can't be read or parsed keeps its last good entry, with that entry's own time, so the
app can say how old it is. Polite: robots.txt is honoured, one request per resort per run, an identifying
User-Agent, 20 s timeouts.
"""
import concurrent.futures as cf
import datetime as dt
import gzip
import html
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "LapinTerrainStatus/1.0 (+https://github.com/burrow-works/lapin-site)"
OLD = "https://raw.githubusercontent.com/burrow-works/lapin-site/terrain/status.json"
# Readings browse.py made in headless Chromium (hourly, lift hours only) for pages built by script.
BROWSER = "https://raw.githubusercontent.com/burrow-works/lapin-site/terrain-browser/browser.json"
FORMAT = 1
_robots = {}
_browser = {}
_pages = threading.local()      # Dec 2026: one resort's pages, so its run counts (`runs`) don't fetch a page twice


def unzip(body):
    """Dec 2026: some feeds (yukiyama's, Japan) send gzip whether or not it was asked for; urllib doesn't undo it."""
    if body[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(body)
        except (OSError, EOFError):
            return body
    return body


def get(url):
    cache = getattr(_pages, "cache", None)
    if cache is not None and url in cache:
        return cache[url]
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        page = unzip(r.read(8_000_000)).decode("utf-8", "replace")
    if cache is not None:
        cache[url] = page
    return page


def allowed(url):
    p = urllib.parse.urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        # Dec 2026: read robots.txt as LapinTerrainStatus, not with RobotFileParser.read(), which sends Python's
        # default User-Agent: sites behind a firewall answer that with 403, which RobotFileParser takes as "disallow
        # everything", so resorts whose robots.txt allows us (Killington, Smuggs, Bolton ...) read as refused. A 401
        # or 403 to our own User-Agent still refuses everything; any other 4xx means no rules, as in RobotFileParser.
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                rp.parse(r.read(500_000).decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                rp.disallow_all = True
            elif 400 <= e.code < 500:
                rp.allow_all = True
            else:
                rp = None                # server error: treat as no rules, as before
        except Exception:
            rp = None                    # robots.txt unreachable (not refused): treat as no rules
        _robots[host] = rp
    rp = _robots[host]
    return rp is None or rp.can_fetch(UA, url)


def vail(src):
    page = get(src["url"])
    i = page.find("TerrainStatusFeed")
    if i < 0:
        raise ValueError("no TerrainStatusFeed")
    i = page.index("=", i) + 1
    feed, _ = json.JSONDecoder().raw_decode(page[i:].lstrip())
    # Lift Status: 0 closed, 1 open, 2 on hold (running today, stopped for now), 3 scheduled.
    lifts = feed.get("Lifts") or []
    if not lifts:
        raise ValueError("feed lists no lifts yet")                     # a page not set up for the season
    trails = [t for a in feed.get("GroomingAreas") or [] for t in a.get("Trails") or []]
    open_trails = [t["Name"] for t in trails if t.get("IsOpen")]
    # Dec 2026 (Wildcat, Dec 8: "Tomcat Triple is on Wind Hold", then "closed for the day due to high winds"): a lift
    # on hold counts as open only while a run is open. Before any run opens, a hold means nothing is turning yet, and
    # "1 of 5 lifts, 0 of 48 runs" was held back as a reading that doesn't add up.
    held = (1, 2) if open_trails or not trails else (1,)
    open_lifts = [l["Name"] for l in lifts if l.get("Status") in held]
    return dict(lifts=[len(open_lifts), len(lifts)], trails=[len(open_trails), len(trails)],
                openLifts=open_lifts, openTrails=open_trails, url=src["url"])


def mtnpowder(src):
    lifts, trails = [], []
    for rid in src["ids"]:
        d = json.loads(get(f"https://www.mtnpowder.com/feed?resortId={rid}"))
        for a in d.get("MountainAreas") or []:
            lifts += a.get("Lifts") or []
            trails += a.get("Trails") or []
    if not lifts:
        raise ValueError("feed has no lifts")
    is_open = lambda x, ok: (x.get("StatusEnglish") or x.get("Status") or "").strip().lower() in ok  # noqa: E731
    open_lifts = [l["Name"] for l in lifts if is_open(l, ("open", "hold", "on hold"))]
    open_trails = [t["Name"] for t in trails if is_open(t, ("open",))]
    return dict(lifts=[len(open_lifts), len(lifts)], trails=[len(open_trails), len(trails)],
                openLifts=open_lifts, openTrails=open_trails, url=src.get("page"))


SEP = r"\s*(?:of|/|out of)\s*"
LIFT, TRAIL = r"(?:lifts?|chairs?)", r"(?:trails?|runs?|slopes?)"
# Three ways pages print it. A page sticks to one, but read loosely they overlap: "5 of 12 lifts Open 17 of 139
# trails Open" (Banff Sunshine) also contains "lifts Open 17 of 139", and "Lifts Open 3 / 3 Trails Open 16 / 20"
# (Martock) also contains "3 / 3 Trails Open". So each style is tried for both lifts and trails, and the style that
# reads more of the two wins (ties in this order).
STYLES = (
    r"\b(\d+){SEP}(\d+)\s+{noun}\s+open\b",            # 5 of 12 lifts open
    r"\bopen\s+{noun}\s*:?\s*(\d+){SEP}(\d+)",          # Open Lifts 0/7
    r"\b{noun}\s+open\s*:?\s*(\d+){SEP}(\d+)",          # Lifts Open 0 of 8
    # Dec 2026, last so they only win where the three above read less:
    r"\b{noun}\s+(\d+)\s*/\s*(\d+)",                    # Lifts 1 /6 (Grand Targhee)
    r"\b(\d+)\s*/\s*(\d+)\s+{noun}\b",                   # 0/4 LIFTS (Tenney)
)


def pair(text, noun, style):
    m = re.search(style.format(SEP=SEP, noun=noun), text, re.I)
    if m:
        o, t = int(m.group(1)), int(m.group(2))
        if 0 < t <= 400 and o <= t:
            return [o, t]
    return None


def read_counts(text, only=None):
    best = (None, None)
    for style in (STYLES if only is None else STYLES[only:only + 1]):
        got = (pair(text, LIFT, style), pair(text, TRAIL, style))
        if sum(x is not None for x in got) > sum(x is not None for x in best):
            best = got
    return best


def counts(src):
    page = get(src["url"])
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    lifts, trails = read_counts(text, src.get("style"))   # "style": an index into STYLES, where another misreads
    if src.get("what") == "lifts":
        trails = None      # a page whose trail counts are per difficulty ("Easiest 0 of 8 trails open"): lifts only
    if src.get("what") == "trails":
        lifts = None       # read for its runs only (`runs`)
    if not lifts and not trails:
        raise ValueError("no counts on the page")
    out = dict(url=src["url"])
    if lifts:
        out["lifts"] = lifts
    if trails:
        out["trails"] = trails
    return out


def boyne_text(page):
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", body)))
    return re.sub(r"(\s*\|\s*)+", " | ", text)


def boyne_read(text):
    """Boyne's printable report: "Updated At: 11/27/2026 3:09:54 PM | ... 0 | / 73 | Trails | 0 | / 14 | Lifts"."""
    def count(noun):
        # Loon: "0 | / 14 | Lifts". Sunday River: "OPEN LIFTS | 1 | LIFTS OF 19".
        m = re.search(rf"(\d+) \| / (\d+) \| {noun}\b", text) or \
            re.search(rf"open {noun} \| (\d+) \| {noun} of (\d+)", text, re.I)
        return [int(m.group(1)), int(m.group(2))] if m and 0 < int(m.group(2)) <= 400 and int(m.group(1)) <= int(m.group(2)) else None
    m = re.search(r"Updated At: (\d{1,2})/(\d{1,2})/(\d{4}) (\d{1,2}):(\d{2}):\d{2} ([AP]M)", text)
    at = None
    if m:
        mo, d, y, h, mi, ap = int(m[1]), int(m[2]), int(m[3]), int(m[4]) % 12, int(m[5]), m[6]
        local = dt.datetime(y, mo, d, h + (12 if ap == "PM" else 0), mi)
        at = local + dt.timedelta(hours=5)          # US Eastern standard time; the season is winter
    else:
        # Sunday River gives the report's day ("Snow Report for Sunday, November 29 2026 as of 02:59:32") with a time
        # that could be either half of the day: a report from an earlier day is that old, one from today is now.
        m = re.search(r"Snow Report for \w+, (\w+) (\d{1,2}) (\d{4})", text)
        if m:
            try:
                day = dt.datetime.strptime(f"{m[1]} {m[2]} {m[3]}", "%B %d %Y").date()
                today = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).date()
                at = None if day == today else dt.datetime.combine(day, dt.time(21))   # 4 pm Eastern that day
            except ValueError:
                pass
    return count("Lifts"), count("Trails"), at


def boyne_lift_list(page):
    """Dec 2026: Sugarloaf's and Pleasant Mountain's reports print "OPEN LIFTS | 3" with no total, but list every lift
    under "Lift Schedule" with an open or closed icon. Count the list: (open, total), or None without one."""
    i = page.find("Lift Schedule</h3>")
    if i < 0:
        return None
    end = page.find("</ul>", i)
    rows = re.findall(r"<li>\s*<img[^>]+src=\"([^\"]+)\"", page[i:end if end > 0 else None])
    if not rows or len(rows) > 400:
        return None
    names = [os.path.basename(r).lower() for r in rows]
    # Open icons: "...open..." (Sugarloaf, Pleasant Mountain), "fax-day/-night/-dayNight" (Boyne Mountain), "green-check"
    return [sum(1 for n in names if re.search(r"open|check|day|night", n) and "clos" not in n), len(rows)]


def boyne_trail_list(page):
    """Dec 2026: the same reports list the runs after the lifts, one heading per area (Sugarloaf: "Double Runner",
    "SuperQuad", ...), each run with the same open or closed icon, and the terrain parks last. Count every area's
    list from the end of the lift list to the terrain parks: (open, total), or None. Sugarloaf's "OPEN TRAILS | 5"
    has no total; its lists give 5 of 176."""
    i = page.find("Lift Schedule</h3>")
    if i < 0:
        return None
    i = page.find("</ul>", i)
    end = page.find("Terrain Parks</h3>", i)
    rows = re.findall(r"<li>\s*<img[^>]+src=\"([^\"]+)\"", page[i:end if end > 0 else None])
    if len(rows) < 5 or len(rows) > 400:
        return None
    names = [os.path.basename(r).lower() for r in rows]
    return [sum(1 for n in names if re.search(r"open|check|day|night", n) and "clos" not in n), len(rows)]


def open_lifts(src):
    """A report that prints only how many lifts are open ("0 OPEN LIFTS", Cannon): the total is the resort's lift
    count from sources.json ("lifts_total", taken from the roster's own count and noted there)."""
    page = get(src["url"])
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    # A page whose labels come before their numbers ("Runs Open 0 Lifts Open 2", Chestnut) gives its own `pattern`:
    # read loosely, "0 Lifts Open" there would take the runs' number.
    m = (re.search(src["pattern"], text, re.I) if src.get("pattern") else
         re.search(r"\b(\d+)\s+open\s+lifts\b", text, re.I) or re.search(r"\b(\d+)\s+lifts\s+open\b", text, re.I))
    total = int(src["lifts_total"])
    if not m or int(m.group(1)) > total:
        raise ValueError("no open-lift count on the page")
    out = dict(url=src["url"], lifts=[int(m.group(1)), total])
    t = re.search(r"\b(\d+)\s+open\s+trails\b", text, re.I)
    if t and src.get("trails_total") and int(t.group(1)) <= int(src["trails_total"]):
        out["trails"] = [int(t.group(1)), int(src["trails_total"])]
    return out


def rows(src):
    """Dec 2026: a page that lists each lift with its status (Grouse, Beaver Mountain, China Peak, Greek Peak).

    sources.json gives `start` and `end` (patterns around the lift list in the page's text, which reads as
    "name | status | name | status ...") and `row`, a pattern with two groups, the lift's name and its status; a status
    matching `open` (default "open|on hold|hold") counts as open. Total = the rows found, so no roster count is used.
    "raw": true matches the page's HTML instead of its text, for a page that gives a lift's status only as a class name
    (Le Relais: `<td>Téléski simple</td> <td><span class="element-status close">`). A name the row pattern takes across
    two cells ("A | Télésiège triple", Saint-Bruno) is joined with a space. "order": "status,name" for a row pattern
    whose groups come the other way round (Telluride's table: the status icon, then the name). `max` (default 60, 200
    for runs) is the most rows a list may have (Lumiplan's bulletin for the Grand Massif lists 70 lifts)."""
    page = get(src["url"])
    text = page if src.get("raw") else boyne_text(page)
    s = re.search(src["start"], text, re.I)
    if not s:
        raise ValueError("no lift list on the page")
    e = re.search(src["end"], text[s.end():], re.I) if src.get("end") else None
    seg = text[s.end(): s.end() + e.start()] if e else text[s.end():]
    if not seg.lstrip().startswith("|"):
        seg = " | " + seg          # the start pattern may have taken the first row's separator
    pairs = re.findall(src["row"], seg, re.I | re.S)
    if src.get("order") == "status,name":     # a table with the status before the name (Telluride's status icons)
        pairs = [(n, st) for st, n in pairs]
    # A name with markup inside ("Pejo Fonti -<br />Tarlenta", Pejo's raw table) loses the tags.
    found = [(re.sub(r"\s*\|\s*|\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", n))).strip(), st.strip())
             for n, st in pairs]
    if src.get("dedupe"):      # a lift listed under two villages (Snow Space Salzburg's Panorama Link) counts once
        found = [r for i, r in enumerate(found) if not r[0] or r not in found[:i]]
    if len(found) < 2 or len(found) > src.get("max", 200 if src.get("what") == "trails" else 60):
        raise ValueError(f"{len(found)} lifts in the list")
    is_open = re.compile(src.get("open", "open|on hold|hold"), re.I)
    n_open = sum(1 for _, st in found if is_open.fullmatch(st))
    # A row pattern whose name group is empty counts statuses only, for a page that prints its names in one block and
    # their statuses in the next (Black Mountain's runs): the names aren't listed then.
    open_names = [n for n, st in found if n and is_open.fullmatch(st)]
    # "what": "trails" for a page that lists runs, not lifts (West Mountain).
    # "updated" as in pattern: the report's own time (Lumiplan's bulletins: "Last Update 12/09/2026 at 7:08 AM").
    if src.get("what") == "trails":
        return with_report_time(dict(url=src["url"], trails=[n_open, len(found)], openTrails=open_names), src, text)
    return with_report_time(dict(url=src["url"], lifts=[n_open, len(found)], openLifts=open_names), src, text)


def walk(o, path):
    """The items at a dotted path in a JSON document: "facilities.areas.area.*.lifts.lift.*", where * is every item
    of a list or every value of an object. Yields (key, item); key is the object key a * took, or None."""
    items = [(None, o)]
    for part in path.split("."):
        nxt = []
        for _, it in items:
            if part == "*":
                if isinstance(it, list):
                    nxt += [(None, x) for x in it]
                elif isinstance(it, dict):
                    nxt += list(it.items())
            elif isinstance(it, dict) and it.get(part) is not None:
                nxt.append((None, it[part]))
        items = nxt
    return items


def iso_utc(value):
    """An ISO 8601 time with its offset ("2026-12-03T00:00:02Z", "2026-12-02T06:00:00.000-07:00") as naive UTC."""
    t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return t.astimezone(dt.timezone.utc).replace(tzinfo=None) if t.tzinfo else t


def pick(it, path):
    """A value inside one item by a dotted path ("popup.title", "Status.Open"); None when any step is missing."""
    for part in path.split("."):
        if not isinstance(it, dict):
            return None
        it = it.get(part)
    return it


def json_list(src):
    """Dec 2026: a resort's own JSON feed, the one its lift status page loads, listing each lift with its status
    (Big Sky's, Brighton's and Cypress's "reportpal", Aspen's LiftStatus feed, Ski Santa Fe, Jackson Hole).

    sources.json gives `list`, the dotted path to the lifts (see walk), `name` and `status`, the keys in each (dotted
    for a nested one: "popup.title" in Intermaps' feeds, "Status.Open" (true/false) in Wachusett's; `name`
    "@key" takes the object key, for a feed keyed by lift: "silver_king_lift" reads "Silver King Lift"), and optionally `open` (default "open|on hold|on_hold|hold")
    and `updated`, the path to the feed's own time for its lifts, used as the reading's time. `max` (default 60) is the
    most lifts a reading may have, for the big linked Alpine areas (Ski Arlberg: 85). `trails`, a path to the runs
    in the same feed with the same `status` key (Intermaps' "slopes.*"), adds the run counts; `access` (see below) names
    lifts that run for non-skiers too. `where`, {key: value}, keeps only the items whose keys (dotted) have those
    values, for a feed that mixes kinds (SilverStar's trails feed: "type": "alpine_trail" among bike and Nordic trails);
    a list of values keeps any of them (Powdr's lift feeds: "season": ["winter", "all"], leaving out summer lifts)."""
    data = json.loads(get(src["url"]))
    found, times = [], []
    where = src.get("where") or {}
    for key, it in walk(data, src["list"]):
        if not isinstance(it, dict) or any(pick(it, k) not in (v if isinstance(v, list) else [v]) for k, v in where.items()):
            continue
        if src.get("name") == "@key":
            name = str(key).replace("_", " ").title() if key is not None else None
        else:
            name = pick(it, src.get("name", "name"))
        st = pick(it, src.get("status", "status"))
        if name is not None and st is not None:
            found.append((str(name).strip(), str(st).strip()))
            if src.get("item_time"):
                times.append(pick(it, src["item_time"]))
    runs_only = src.get("what") == "trails"      # a feed read for its runs (`runs`)
    if len(found) < 2 or len(found) > src.get("max", 400 if runs_only else 60):
        raise ValueError(f"{len(found)} {'runs' if runs_only else 'lifts'} in the feed")
    is_open = re.compile(src.get("open", "open|on hold|on_hold|hold"), re.I)
    # Dec 2026: `item_time`, the key of each item's own time (yukiyama: "updateDate"), for a feed where a lift keeps
    # the last status it was given until someone changes it: Sugadaira's lifts still said OPERATING in December, set
    # last February. An item set open before this season began (1 August; `item_max_age_h` sets a window in hours
    # instead) counts as closed. Open lifts aren't touched every day (Goryu's were set on 6 Dec and still ran on the
    # 9th), so nothing shorter than the season is safe by default. The newest item time is the reading's time, so a
    # feed nobody has touched lately is doubted (see doubt()).
    newest = None
    if src.get("item_time"):
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        if src.get("item_max_age_h"):
            since = now - dt.timedelta(hours=src["item_max_age_h"])
        else:
            since = dt.datetime(now.year if now.month >= 8 else now.year - 1, 8, 1)
        stamps = []
        for t in times:
            try:
                stamps.append(iso_utc(t) if t else None)
            except ValueError:
                stamps.append(None)
        found = [(n, st if (ts and ts >= since) or not is_open.fullmatch(st) else "stale")
                 for (n, st), ts in zip(found, stamps)]
        newest = max((ts for ts in stamps if ts), default=None)
    open_names = [n for n, st in found if is_open.fullmatch(st)]
    if runs_only:
        return dict(url=src["url"], trails=[len(open_names), len(found)], openTrails=open_names)
    trails = None
    if src.get("trails"):
        runs = [str(pick(it, src.get("status", "status"))).strip() for _, it in walk(data, src["trails"])
                if isinstance(it, dict) and pick(it, src.get("status", "status")) is not None]
        if runs:
            trails = [sum(1 for st in runs if is_open.fullmatch(st)), len(runs)]
    # Dec 2026: `access`, a pattern for lifts that also carry walkers and sightseers all year (a cog railway, a
    # funicular, a valley cable car: the Zugspitzbahn, Brauneck's gondola). Before the slopes open they run with every
    # run closed, which read as "1 of 19 lifts open, 0 runs" and was held back. They count as open only while the feed
    # has a run open (in a feed without runs: while another lift is open), so such a day reads as closed for skiing,
    # which it is.
    out = dict(url=src["url"], lifts=[len(open_names), len(found)], openLifts=open_names)
    if trails is not None:
        out["trails"] = trails
    out = skiing_lifts(out, src)
    if src.get("updated"):
        got = walk(data, src["updated"])
        if got and got[0][1]:
            out["reported"] = iso_utc(got[0][1]).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif newest:
        out["reported"] = newest.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out


def skiing_lifts(entry, src):
    """`access` (see json_list): lifts that run for others than the public skier (walkers, sightseers, a race team)
    count as open only while a run is open (in a reading without runs: while another lift is open). Applied after
    the runs are added (`runs`), so it works for any reader that names its open lifts; applying it twice changes
    nothing."""
    names = entry.get("openLifts")
    if not src.get("access") or not names or not entry.get("lifts"):
        return entry
    acc = re.compile(src["access"], re.I)
    others = [n for n in names if not acc.search(n)]
    trails = entry.get("trails")
    if (trails[0] == 0) if trails else not others:
        entry = dict(entry, openLifts=others, lifts=[len(others), entry["lifts"][1]])
    return entry


def json_counts(src):
    """Dec 2026: a resort's own JSON feed that gives only counts (Taos: {"liftsOpen": 4, "liftsTotal": 10, ...}).
    sources.json gives the dotted paths (see walk) `lifts_open`, `lifts_total` and optionally `trails_open`,
    `trails_total`."""
    data = json.loads(get(src["url"]))

    def num(path):
        got = walk(data, path) if path else []
        return int(got[0][1]) if got and str(got[0][1]).isdigit() else None

    out = dict(url=src.get("page") or src["url"])
    for what in ("lifts", "trails"):
        o, t = num(src.get(f"{what}_open")), num(src.get(f"{what}_total"))
        if o is not None and t and 0 < t <= (400 if what == "trails" else 60) and o <= t:
            out[what] = [o, t]
    need = src.get("what", "lifts")
    if need not in out:
        raise ValueError(f"no {'run' if need == 'trails' else 'lift'} counts in the feed")
    return out


def pattern(src):
    """Dec 2026: a page whose counts read in its own words ("Télésièges | 0/7 | ouverts", Mont Sutton; "Remontées
    mécaniques ouvertes | 0/6", Owl's Head). sources.json gives `lifts` and optionally `trails`, each a pattern with
    two groups (open, total), matched on the page's text with cells separated by " | " (as rows reads it). `max`
    (default 60) is the most lifts a count may have (the 4 Vallées: 75). "raw": true matches the page as fetched (a
    script that sets the numbers, Nakiska's refresh.php). A pattern with one group, the open count, takes its total
    from `trails_total`, the resort's own published count, noted in the entry."""
    page = get(src["url"])
    text = page if src.get("raw") else boyne_text(page)
    out = dict(url=src["url"])
    for what in ("lifts", "trails"):
        m = re.search(src[what], text, re.I) if src.get(what) else None
        if not m:
            continue
        o = int(m.group(1))
        t = int(m.group(2)) if m.re.groups >= 2 else int(src.get(f"{what}_total") or 0)
        if 0 < t <= (400 if what == "trails" else src.get("max", 60)) and o <= t:
            out[what] = [o, t]
    need = src.get("what", "lifts")
    if need not in out:
        raise ValueError(f"no {'run' if need == 'trails' else 'lift'} count on the page")
    # "updated" (with "updated_format", strptime of its groups joined by spaces) is the report's own time, local to
    # the resort ("utc_offset", default -5, US Eastern standard time): King Pine's report still said "Updated:
    # 08:15am, April 22, 2026" in December, and an old report isn't today's numbers (see doubt()).
    return with_report_time(out, src, text)


_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
       "December"]
# `updated_lang`: month names on a report written in another language, in the year's order.
MONTH_NAMES = {lang: dict(zip(names.split(), _EN)) for lang, names in {
    "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "de": "januar februar märz april mai juni juli august september oktober november dezember",
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
}.items()}


def with_report_time(out, src, text):
    """`updated` / `updated_format` / `utc_offset` (see pattern) on any page reader: the report's own time."""
    m = re.search(src["updated"], text, re.I) if src.get("updated") else None
    if m:
        stamp = " ".join(m.groups())
        if src.get("updated_lang"):     # "6 dicembre 2026" (Civetta): the month's name in English for strptime's %B
            names = MONTH_NAMES[src["updated_lang"]]
            stamp = re.sub(r"[^\W\d_]+", lambda w: names.get(w.group(0).lower(), w.group(0)), stamp)
        local = dt.datetime.strptime(stamp, src["updated_format"])
        out["reported"] = (local - dt.timedelta(hours=src.get("utc_offset", -5))).strftime("%Y-%m-%dT%H:%M:%SZ")
    return out


def alta(src):
    """Dec 2026: Alta's lift and terrain status page carries its data as JSON; "liftStatus": {"lifts": [{"name": ..,
    "open": true|false}, ..]} is the lift list the page draws."""
    page = get(src["url"])
    i = page.find('"liftStatus":')
    if i < 0:
        raise ValueError("no liftStatus in the page")
    data, _ = json.JSONDecoder().raw_decode(page[i + len('"liftStatus":'):])
    lifts = [(l["name"], bool(l.get("open"))) for l in data.get("lifts", []) if l.get("name")]
    if len(lifts) < 3:
        raise ValueError(f"{len(lifts)} lifts in the page data")
    open_names = [n for n, o in lifts if o]
    out = dict(url=src["url"], lifts=[len(open_names), len(lifts)], openLifts=open_names)
    # The same data's "operations" gives the runs as counts: "runs":{"open":98,"total":118}.
    m = re.search(r'"operations":\{"lifts":\{[^}]*\},"runs":\{"open":(\d+),"total":(\d+)\}', page)
    if m and 0 < int(m[2]) <= 400 and int(m[1]) <= int(m[2]):
        out["trails"] = [int(m[1]), int(m[2])]
    return out


def boyne(src):
    page = get(src["url"])
    lifts, trails, at = boyne_read(boyne_text(page))
    if not lifts:
        lifts = boyne_lift_list(page)
    if not trails:
        trails = boyne_trail_list(page)
    if not lifts and not trails:
        raise ValueError("no counts in the report")
    out = dict(url=src.get("page") or src["url"])
    if lifts:
        out["lifts"] = lifts
    if trails:
        out["trails"] = trails
    if at:
        out["reported"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out


RCR_SET = re.compile(r"getElementById\('snowReport(\w+?)Status\d*'\)\.innerHTML\s*=\s*\"([^\"]*)\"")
RCR_NOT_LIFTS = re.compile(r"Face|CrossCountry|Tube|Rail|Nordic|Park", re.I)
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"), 1)}


def rcr_when(page, tz, now=None):
    """The report's own time: "APRIL 23, 2026 | 10:05am" / "Dec 2, 2026" (the lifts' save date) or
    "2026-11-11 9:38" (last update), local time at UTC+tz, never later than now."""
    now = now or dt.datetime.now(dt.timezone.utc)
    m = re.search(r"LiftsSaveDate'\)\.innerHTML\s*=\s*\"\s*([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),\s*(\d{4})"
                  r"(?:\s*\|\s*(\d{1,2}):(\d{2})\s*([ap]m))?", page, re.I)
    if m:
        mon, day, year, hh, mm, ap = m.groups()
        if not hh:
            # A date only, as Sunday River's: from today it is now, from an earlier day 4 pm that day.
            day_ = dt.date(int(year), MONTHS[mon.lower()], int(day))
            if day_ >= (now + dt.timedelta(hours=tz)).date():
                return now
            hh, mm, ap = "4", "00", "pm"
        h = int(hh) % 12 + (12 if ap.lower() == "pm" else 0)
        local = dt.datetime(int(year), MONTHS[mon.lower()], int(day), h, int(mm))
    else:
        m = re.search(r"(?:lastupdate|applicationDate)'\)\.innerHTML\s*=\s*(?:unescape\()?[\"']"
                      r"(\d{4})-(\d{2})-(\d{2}) (\d{1,2}):(\d{2})", page)
        if not m:
            return None
        local = dt.datetime(*map(int, m.groups()))
    at = local.replace(tzinfo=dt.timezone(dt.timedelta(hours=tz)))
    return min(at, now).astimezone(dt.timezone.utc)


def rcr(src):
    """Dec 2026: Resorts of the Canadian Rockies sites (Kicking Horse, Fernie, Kimberley, Nakiska, Mont-Sainte-Anne)
    fill their snow report from /refresh/refresh.php, which sets each element by script. The western four set one
    element per lift, snowReport<Lift>Status = "GOLDEN EAGLE EXPRESS: CLOSED" (tube, rail park, cross-country and
    terrain-face elements left out); Mont-Sainte-Anne sets only "Jour 0 / 9", its day lifts open of all; Stoneham its
    day table with "Remontées 0 / 6" and "Pistes ouvertes 0 / 43"."""
    page = get(src["url"])
    found = {}
    for key, val in RCR_SET.findall(page):
        name, sep, status = html.unescape(re.sub(r"<[^>]+>", "", val)).partition(":")
        if not sep or RCR_NOT_LIFTS.search(key):
            continue
        found.setdefault(name.strip().title(), status.strip().split("|")[0].strip().lower())
    out = dict(url=src.get("page") or src["url"])
    if len(found) >= 2:
        open_names = [n for n, st in found.items() if st.startswith(("open", "hold", "on hold"))]
        out.update(lifts=[len(open_names), len(found)], openLifts=open_names)
    else:
        m = re.search(r"Jour\s*<div[^>]*>\s*(\d+)\s*/\s*(\d+)", page)
        if m:
            out["lifts"] = [int(m.group(1)), int(m.group(2))]
        else:
            # Stoneham (Dec 2026): the day's table, conditionsDay, prints "Pistes ouvertes | 0 / 43 | Remontées | 0 / 6".
            day = re.search(r"getElementById\('conditionsDay'\)\.innerHTML\s*=\s*'(.*?)';\s*\}", page, re.S)
            text = boyne_text(day.group(1)) if day else ""
            lifts = re.search(r"Remont\S*es \| (\d+) / (\d+) \|", text)
            trails = re.search(r"Pistes ouvertes \| (\d+) / (\d+) \|", text)
            if not lifts or not 0 < int(lifts.group(2)) <= 60 or int(lifts.group(1)) > int(lifts.group(2)):
                raise ValueError("no lift status in the refresh script")
            out["lifts"] = [int(lifts.group(1)), int(lifts.group(2))]
            if trails and int(trails.group(1)) <= int(trails.group(2)):
                out["trails"] = [int(trails.group(1)), int(trails.group(2))]
    at = rcr_when(page, src.get("tz", -7))
    if at:
        out["reported"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out


KINDS = {"vail": vail, "mtnpowder": mtnpowder, "counts": counts, "boyne": boyne, "open_lifts": open_lifts,
         "rows": rows, "alta": alta, "rcr": rcr, "json": json_list,
         "jsoncounts": json_counts, "pattern": pattern}


def add_also(entry, src):
    """Dec 2026: a resort whose lifts are published on more than one page (Alpe Cimbra: Folgaria and Lavarone) names
    the other pages in `also`, a list of entries (each takes the resort's options, such as kind and row, unless it gives
    its own; at least its url). Their lifts, and runs
    where every part has them, are added to the reading. A part that can't be read fails the whole reading, so a
    partial count never stands for the resort."""
    for part in src.get("also") or []:
        p = {k: v for k, v in src.items() if k not in ("also", "runs", "page", "note", "updated")}
        p.update(part)
        if not allowed(p["url"]):
            raise ValueError(f"robots.txt disallows {p['url']}")
        got = KINDS[p["kind"]](p)
        need = "lifts" if "lifts" in entry else "trails"      # a runs reader (`runs` with its own `also`) adds runs
        if need not in got or need not in entry:
            raise ValueError(f"no {need} in {p['url']}")
        entry = dict(entry)
        for what, names in (("lifts", "openLifts"), ("trails", "openTrails")):
            if what in entry and what in got:
                entry[what] = [entry[what][0] + got[what][0], entry[what][1] + got[what][1]]
                if names in entry or names in got:
                    entry[names] = list(entry.get(names) or []) + list(got.get(names) or [])
            elif what in entry:
                entry.pop(what)
                entry.pop(names, None)
        if got.get("reported") and (not entry.get("reported") or got["reported"] < entry["reported"]):
            entry["reported"] = got["reported"]
    return entry


def add_runs(entry, src):
    """Dec 2026 (Blake: King Pine showed 4 lifts open and no runs): a resort whose reader gives lifts only can name a
    second reader for its runs in `runs`, an entry of its own (kind, url, and that kind's options; kind and url default
    to the resort's), read as runs ("what": "trails"). It reads the resort's own published runs: a list with statuses,
    or "N of M runs open". Only real counts are added (0 < total <= 400, open <= total); when it can't read them the
    lift reading still stands, without runs. A browser entry's runs come from the same rendered page."""
    if not src.get("runs") or entry.get("trails"):
        return entry
    r = dict(src["runs"])
    r.setdefault("kind", src["kind"])
    r.setdefault("url", src["url"])
    r["what"] = "trails"
    try:
        if r["url"] != src["url"] and not allowed(r["url"]):
            return entry
        got = add_also(KINDS[r["kind"]](r), r)     # runs spread over several feeds (Niseko's four areas)
    except Exception:
        return entry
    t = got.get("trails")
    if t and 0 < t[1] <= 400 and 0 <= t[0] <= t[1]:
        entry["trails"] = t
        if got.get("openTrails"):
            entry["openTrails"] = got["openTrails"]
    return entry


# Dec 2026: readings that contradict themselves. The resort's page is out of step with itself, so the app can't tell
# which half is true: such a reading goes to `doubted` (with why) instead of `resorts`, and the app shows no live
# status for that resort until the next reading adds up.
DOUBT_HOURS = (10, 16)     # runs listed open before the lifts start (or after they stop) aren't a contradiction


def doubt(entry, lon, now):
    """Why a reading can't be trusted, or None. Lifts turning with every run closed; or, in the middle of the ski day
    (local time from longitude), runs open with no lift turning and none having run today; or, from 10 am local
    (Blake: "10 am since lifts will be turning"), a reading from an earlier ski day: a report not updated today, or
    a reader that has failed since yesterday, whose numbers would otherwise read as today's."""
    hour = (now + dt.timedelta(hours=round(lon / 15))).hour
    at = entry.get("at")
    if at and hour >= DOUBT_HOURS[0]:
        then = dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if local_day(then, lon) < local_day(now, lon):
            return f"last updated {local_day(then, lon)}, not yet today"
    lifts, trails = entry.get("lifts"), entry.get("trails")
    if not lifts or not trails:
        return None
    if lifts[0] > 0 and trails[0] == 0:
        return f"{lifts[0]} of {lifts[1]} lifts open but 0 of {trails[1]} runs"
    if trails[0] > 0 and lifts[0] == 0 and not entry.get("liftsPeak") and DOUBT_HOURS[0] <= hour < DOUBT_HOURS[1]:
        return f"{trails[0]} of {trails[1]} runs open but no lift has run today"
    return None


def local_day(now, lon):
    """The resort's ski day: local time from its longitude (an hour per 15 degrees), the day starting at 4 am."""
    return (now + dt.timedelta(hours=round(lon / 15) - 4)).date().isoformat()


def run(item):
    rid, src = item
    url = src.get("url") or f"https://www.mtnpowder.com/feed?resortId={src['ids'][0]}"
    if src.get("browser"):
        return browser_reading(rid)
    try:
        if not allowed(url):
            return rid, None, "robots.txt disallows"
        _pages.cache = {}
        entry = skiing_lifts(add_runs(add_also(KINDS[src["kind"]](src), src), src), src)
        entry = {k: v for k, v in entry.items() if v is not None}
        entry["kind"] = src["kind"]
        # Dec 2026: `url` is the link the app opens ("Show what's open"). A reader that fetches a data feed (Intermaps,
        # reportpal, a resort's API) would otherwise publish the feed's address, so a source's `page`, the resort's
        # own lift and trail status page, is the link whenever it has one.
        if src.get("page"):
            entry["url"] = src["page"]
        # The report's own time when it has one (Boyne's): a report last updated two days ago is two days old,
        # however recently it was read.
        entry["at"] = entry.pop("reported", None) or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return rid, entry, None
    except Exception as e:
        return rid, None, f"{type(e).__name__}: {str(e)[:120]}"
    finally:
        _pages.cache = None


def browser_reading(rid, now=None):
    """A page that only a browser can read is read by browse.py, hourly in lift hours, not here: take its last reading,
    with the time it was read, for a day and a half (overnight it is the day's last reading)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    got = (_browser.get("readings") or {}).get(rid)
    if got and keep(got, now):
        return rid, dict(got), None
    err = ((_browser.get("failing") or {}).get(rid) or {}).get("error")
    return rid, None, err or "no browser reading in the last 36 hours"


def mark(entry, prev, day):
    """The day's peak and the last day anything ran, from this reading and the previous file's entry.

    liftsPeak: the most lifts seen open in the resort's ski day, so after closing "0 open" doesn't hide that they ran.
    lastRan (Lapin 0.125): the last ski day any lift (or, on a page without lifts, any run) was open, carried across
    runs, so the app can tell a mountain that ran yesterday from one that keeps saying it's about to open."""
    if "lifts" in entry:
        peak = entry["lifts"][0]
        if prev.get("day") == day:
            peak = max(peak, prev.get("liftsPeak", 0))
        entry["day"], entry["liftsPeak"] = day, peak
        ran = peak > 0
    else:
        ran = (entry.get("trails") or [0, 0])[0] > 0
    last = day if ran else prev.get("lastRan")
    if last:
        entry["lastRan"] = last
    return entry


def failing_entry(prev, err, now):
    """Since when a source has failed without a break (the app ignores this key; alert.py reads it)."""
    return {"since": (prev or {}).get("since") or now.strftime("%Y-%m-%dT%H:%M:%SZ"), "error": err}


def keep(entry, now):
    """A failed read keeps the last good one for a day and a half: real numbers only, not an empty feed."""
    if not entry or not any((entry.get(k) or [0, 0])[1] for k in ("lifts", "trails")):
        return False
    at = dt.datetime.strptime(entry["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return now - at < dt.timedelta(hours=36)


def main(out_dir):
    sources = json.load(open(os.path.join(HERE, "sources.json")))
    roster = {r["id"]: r for r in json.load(open(os.path.join(HERE, "..", "..", "resorts.json")))["resorts"]}
    for rid, src in sources.items():
        if src["kind"] in ("mtnpowder", "boyne"):
            src["page"] = roster.get(rid, {}).get("website")
    try:
        old_file = json.loads(get(OLD))
    except Exception:
        old_file = {}
    old = old_file.get("resorts", {})
    if any(src.get("browser") for src in sources.values()):
        try:
            _browser.update(json.loads(get(BROWSER)))
        except Exception:
            pass                         # none yet: those resorts read as failing until browse.py has run
    old_failing = old_file.get("failing", {})
    failing, doubted = {}, {}
    resorts, ok, failed = {}, 0, []
    now_dt = dt.datetime.now(dt.timezone.utc)
    with cf.ThreadPoolExecutor(6) as ex:
        for rid, entry, err in ex.map(run, sorted(sources.items())):
            if entry:
                # Lifts stop at closing time, so after hours "0 of 12 open" would hide that they ran: keep the most
                # lifts seen open in the resort's ski day as liftsPeak (the app says "8 of 27 ran today").
                lon = roster.get(rid, {}).get("lon", -75)
                prev = old.get(rid) or (old_file.get("doubted") or {}).get(rid, {}).get("reading") or {}
                mark(entry, prev, local_day(now_dt, lon))
                why = doubt(entry, lon, now_dt)
                if why:
                    doubted[rid] = {"why": why, "reading": entry}
                    continue
                resorts[rid] = entry; ok += 1
            else:
                failed.append(f"{rid} ({err})")
                failing[rid] = failing_entry(old_failing.get(rid), err, now_dt)
                if keep(old.get(rid), now_dt):
                    lon = roster.get(rid, {}).get("lon", -75)
                    why = doubt(old[rid], lon, now_dt)
                    if why:
                        doubted[rid] = {"why": why, "reading": old[rid]}
                    else:
                        resorts[rid] = old[rid]      # last good reading, with its own time
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "status.json"), "w") as f:
        json.dump({"format": FORMAT, "asOf": now, "resorts": resorts, "failing": failing, "doubted": doubted}, f,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"{ok}/{len(sources)} read; kept {len(resorts) - ok} older entries")
    for line in failed:
        print("  failed:", line)
    for rid, d in sorted(doubted.items()):
        print(f"  doubted: {rid} ({d['why']})")
    for rid in sorted(resorts):
        e = resorts[rid]
        print(f"  {rid}: lifts {e.get('lifts')} (peak {e.get('liftsPeak')}) trails {e.get('trails')} at {e['at']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
