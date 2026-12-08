# Live lift status: coverage

Which resorts Lapin can show live open/closed lifts for (`.github/terrain/sources.json`, read every 30 minutes by
`terrain-status`; script-built pages hourly in lift hours by `terrain-browser`). Kept up to date batch by batch.

**Live** = a reader in `sources.json`. **Total** = the roster's downhill resorts (cross-country and sightseeing-only
areas aren't counted): 705 in the US and Canada (288 of them on a pass) and 1,181 abroad (344 on a pass), 1,886 in all.

| | US and Canada | Abroad | All | On a pass (of 632) |
|---|---|---|---|---|
| main before this work (5 Dec 2026) | 116 / 705 | 0 / 1,181 | 116 / 1,886 | 101 |
| + PR #7 (resorts' own JSON feeds, hourly browser reader) | 130 | 0 | 130 | 111 |
| + batch 1 | 136 | 0 | 136 | 117 |
| + batch 2 | 141 | 0 | 141 | 121 |
| + batch 3 | 143 | 17 | 160 | 138 |
| + batch 4 | 143 | 43 | 186 | 149 |
| + batch 5 | 143 | 81 | 224 | 166 |
| + batch 6 | 148 | 85 | 233 | 170 |
| + batch 7 | 148 | 95 | 243 | 177 |
| + batch 8 (Buck Hill) | 149 | 95 | 244 | 178 |
| + batch 9 (7 Dec: Epic, Indy+ and the Northeast) | 158 | 95 | 253 | 187 |
| + batch 10 (7 Dec: Ikon and Indy in North America) | 177 | 95 | 272 | 206 |
| + batch 11 (7 Dec: no-pass and Indy resorts in North America) | 187 | 95 | 282 | 209 |
| + batch 12 (7 Dec: the readable ones kept from batch 11) | 197 | 95 | 292 | 212 |

## Batches (branch `claude/project-thread-13ts0k`, 5 Dec 2026)

Each batch: the reader added, `test_collect` passing, and a one-off live read through `terrain-discover` (step 8 for
plain readers, step 12 for browser ones) showing open and total lifts before it was committed.

### Batch 0: setup

- PR #7 (claude/project-thread-64otj0: 116 -> 130) merged into this branch, since the new readers build on it.
- Fixed a test in PR #7 that depended on the date (`test_last_reading_with_its_own_time` used a 3 Dec reading and
  failed from 5 Dec; once on `main` it would have stopped every `terrain-status` run, which runs the tests first).
- `terrain-discover` step 13 (`discover13.py`, `probe.json`): fetches a list of candidate addresses from GitHub
  Actions and saves the answers to the `discovery-probe` branch (resort sites aren't reachable from Claude sessions).
- `rcr`: Stoneham's day table ("Remontées 0 / 6").

### Batch 1: six resorts (136)

Live reads on 5 Dec (open / total lifts):

| Resort | Pass | Source | Read |
|---|---|---|---|
| Taos | Ikon | the resort's own conditions feed (`jsoncounts`, new kind) | 4/13 lifts, 8/120 trails |
| Le Massif | Ikon | the site header's counts (`counts`) | 2/8 lifts, 7/53 trails |
| Stoneham | Epic | Resorts of the Canadian Rockies refresh script (`rcr`, day table) | 0/6 lifts, 0/43 trails |
| Summit at Snoqualmie | Ikon | Boyne's reportpal feed (`json`) | 0/25 |
| The Highlands | Ikon | Boyne's reportpal feed (`json`) | 0/8 |
| Middlebury Snow Bowl | Indy | Alpine Media widget, headless browser, hourly in lift hours | 0/4 |

### Batch 2: five resorts (141)

New kind `pattern`: a page's own words for its counts, one pattern each for lifts and trails.

| Resort | Pass | Source | Read |
|---|---|---|---|
| Mont Sutton | Indy | conditions page, "Télésièges 0/7 ouverts" (`pattern`) | 0/7 lifts, 0/60 trails |
| Owl's Head | Indy | conditions page, "Remontées mécaniques ouvertes 0/6" (`pattern`) | 0/6 lifts, 0/50 trails |
| Snowy Range | Ikon | home page's Lift Report list (`rows`) | 0/5 |
| Mount Kato | Indy | snow report's lift list, headless browser hourly (`rows`) | 0/9 |
| Discovery Ski Area | none | snow report, "Lifts Open 0/8" (`counts`, lifts only) | 0/8 |

### Batch 3: Intermaps, and six resorts' own feeds (160)

Intermaps draws the interactive piste maps of many Alpine resorts, and each map loads a public JSON feed
(`winter.intermaps.com/<area>/data`) with every lift's and run's status. One reader (`json`, now with `max` for
areas over 60 lifts and `trails` for the run counts) covers all of them. Probing about 175 area names
(`terrain-discover` step 13) found 60 that answer; batches 3 and 4 add the ones that match one roster resort and
were updated within the last ten days.

| Resort | Pass | Source | Read (lifts, runs) |
|---|---|---|---|
| Ischgl | Ikon | Intermaps (silvretta_arena) | 35/46, 54/89 |
| Sölden | Epic | Intermaps | 26/31, 34/58 |
| Ski Arlberg | Epic | Intermaps (85 lifts) | 42/85, 50/200 |
| Zillertal Arena | Epic | Intermaps | 33/52, 38/85 |
| Mayrhofen | Epic | Intermaps | 27/47, 32/62 |
| Hochzillertal-Hochfügen | Epic | Intermaps | 17/47, 26/63 |
| Corvatsch | Ikon | Intermaps | 0/14 (not open yet) |
| Kronplatz | Ikon | Intermaps | 29/32, 43/54 |
| Davos Klosters | | Intermaps, all of Davos Klosters | 18/50, 3/79 |
| Obertauern | Indy | Intermaps | 22/26, 37/86 |
| Stubai Glacier | Snow Card Tirol | Intermaps | 17/25, 18/36 |
| Golm | | Intermaps | 8/9, 6/17 |
| Brandnertal | | Intermaps | 6/15, 6/35 |
| Kitzsteinhorn | Epic | Intermaps | 16/23, 12/33 |
| Kitzbühel | Ikon | KitzSki's own live data (`jsoncounts`) | 30/58 |
| Ponte di Legno-Tonale | Epic | the resort's own counts feed (`jsoncounts`) | 21/29 |
| Silvretta Montafon | Epic | the site's header counts feed (`jsoncounts`) | 15/34 |
| Wachusett | | the resort's own status API (`json`) | 0/8 |
| Holiday Valley | | snow report, headless browser hourly (`counts`) | 0/13, 0/60 |

### Batch 4: 26 more on Intermaps (186)

Braunwald, Feldberg, Grebenzen, Hochkar, Malbun, Zoncolan, Saalbach (Skicircus, 73 lifts), Schladming-Dachstein (83),
Madonna di Campiglio, Garmisch-Classic, Nauders, Pitztal Glacier, Dachstein West, Kreischberg, Katschberg,
Bad Kleinkirchheim, Gerlitzen, Turracher Höhe, Mölltaler Gletscher, Hinterstoder, Hochficht, Saas-Fee, Gstaad,
Sulden, Ofterschwang-Gunzesried, Portes du Soleil (182 lifts). Live reads on 5 Dec, open/total lifts: Braunwald 2/6,
Feldberg 2/13, Grebenzen 6/8, Hochkar 5/8, Malbun 0/4, Zoncolan 6/11, Saalbach 52/73, Schladming 55/83, Madonna di
Campiglio 49/59, Garmisch-Classic 1/19, Nauders 0/15, Pitztal 7/13, Dachstein West 14/21, Kreischberg 11/13,
Katschberg 11/16, Bad Kleinkirchheim 7/23, Gerlitzen 18/21, Turracher Höhe 10/16, Mölltal 6/9, Hinterstoder 7/13,
Hochficht 7/9, Saas-Fee 14/23, Gstaad 14/42, Sulden 8/11, Ofterschwang 0/7, Portes du Soleil 11/182; run counts too
for all but Braunwald.

### Batch 5: 38 more on Intermaps, names guessed from the roster (224)

The roster's resorts in the Alps, Japan and nearby, each tried under its id and its name as Intermaps would write it
(885 guesses, one run of step 13). 59 answered; kept the 38 updated since 25 November whose lift count is close to the
roster's. Live reads on 5 Dec, open/total lifts: Andermatt-Sedrun 8/34 (Epic), Annaberg 0/6, Bergeralm 0/7,
Brauneck 0/19, Cari 0/4, Damüls-Mellau 14/28, Diedamskopf 0/9, Forni di Sopra 4/8, Gargellen 4/8, Geisskopf 2/8,
Goldeck 0/6, Kals-Matrei 8/18, Hoch-Ybrig 9/11, Hochzeiger 5/9 (Indy), Klippitztörl 3/6, Lachtal 7/10,
Lauchernalp 4/6, Loser 4/10, Obergurgl-Hochgurgl 17/26, Kleinwalsertal 9/58 (with Oberstdorf; Indy), Petzen 0/6
(Indy), Piancavallo 3/13, Planneralm 3/6, Rauris 0/10 (Indy), Riesneralm 5/8, Sappada 2/9, Serlesbahnen 0/5,
Sillian 7/8, Sonnenkopf 0/10, Spitzingsee 4/11, Stuhleck 4/12, Sudelfeld 6/13, Tarvisio 10/13, Tauplitz 12/17,
Vent 0/4, Weissensee 1/8, Weissee 0/8, Koralpe 0/7; run counts for all.

### Batch 6: sources from Liftie's resort list (233)

Liftie (an open-source lift status site) lists the address each of its resorts' status comes from. Its addresses for
roster resorts not yet read were tried (step 13); most are on sites whose robots.txt refuses us, but these answer:

| Resort | Pass | Source | Read |
|---|---|---|---|
| Alta Badia | Ikon | open lifts page, "Open lifts 41 / 54" (`pattern`) | 41/54 |
| Red Mountain | Ikon | the resort's own report API (`json`, with the report's time) | 0/9 (opens 12 Dec) |
| Hotham | Epic | lifts and terrain page, "Open Lifts 0/14" (`pattern`) | 0/14, 0/105 runs |
| King Pine | Indy | Resorts Interactive's (Vicomap) map feed (`json`) | 4/5 (removed 8 Dec: see Skipped) |
| Bogus Basin | | trails page, "0 of 10 lifts are open" (`pattern`) | 0/10, 0/93 runs |
| WinSport (Canada Olympic Park) | | hill report's lift list (`rows`) | 0/2 |
| Mt Seymour | | today's conditions, each lift's "Run Status" (`rows`) | 0/4 |
| Campo Felice | | lifts page, "Impianti aperti 0/14" (`pattern`) | 0/14, 0/24 runs |
| Ovindoli | | live page, "Impianti aperti 0 / 12" (`pattern`) | 0/12, 0/24 runs |

### Batch 7: Infosnow, Swiss resorts (243)

Infosnow (APG|SGA) is where many Swiss resorts report their lifts and slopes; each resort has a plain page
(`infosnow.ch/~apgmontagne/?pid=N&tab=web-wi`) reading "Lifts (14 from 33 installations open)". Ids 1-450 were
tried; 29 hold a resort, and these match one roster resort with a count (`pattern`, now with `max`):

| Resort | Pass | Read (lifts, slopes) |
|---|---|---|
| Verbier 4 Vallées (Nendaz's page, all four valleys) | Epic | 27/75, 35/100 |
| Leysin | Magic Pass | 4/13, 4/22 |
| Pizol | Indy | 10/12, 15/40 |
| Leukerbad | Indy | 5/7, 7/19 |
| Aletsch Arena | | 0/35, 0/105 |
| Grächen | | 0/12, 0/11 |
| Flumserberg | | 12/17 |
| Melchsee-Frutt | Magic Pass | 15/16, 9/17 |
| Anzère | Magic Pass | 6/12, 7/35 |
| Jaun | Magic Pass | 1/6, 1/18 |

### Batch 9: Epic, Indy+ and the Northeast (253), 7 Dec 2026

The uncovered resorts were ranked Epic and Indy+ first, Northeast first within them (Blake skis Killington and
Stowe; Stowe was already live). Probe rounds 9-14 (`terrain-discover` step 13) read each site's robots.txt, its terms
of use where it has one, and its status page; each entry was then read live by step 8 (8/8, then Pats Peak).

**Robots fix.** `collect.allowed()` used `RobotFileParser.read()`, which fetches robots.txt with Python's default
User-Agent. Sites behind a firewall answer that with 403, and `RobotFileParser` then treats the site as disallowing
everything. So Killington, Telluride, Smuggs, Bolton, Saddleback, Pats Peak, Berkshire East, Ragged, Snow Ridge,
Peek'n Peak and others read as "robots.txt refuses", although their robots.txt allows us. It now reads robots.txt as
LapinTerrainStatus (as `watch_openings.py` already did). A 401/403 to our own User-Agent still refuses everything.
Tests: `Robots` in `test_collect.py`.

| Resort | Pass | Source | Terms | Read (lifts, trails) |
|---|---|---|---|---|
| Telluride | Epic | its snow report, "Lifts Status 1 /17 lifts open" (`pattern`) | none found | 1/17, 0/149 |
| Jay Peak | Indy+ | the snow report frame on digital.jaypeakresort.com, "Open Lifts 1 / 9" (`pattern`) | none (privacy policy only) | 1/9, 4/82 |
| Burke | Indy+ | lift and trail status page, "Lifts Open 0/5" (`counts`) | policies page: no automated-access clause | 0/5, 0/56 |
| Saddleback | Indy+ | the Lumiplan-style feed its mountain report loads (`json`, only OPEN counts) | lift-product terms only | 0/6 |
| Waterville Valley | Indy+ | the snow report frame on features.waterville.com, lift by lift (`rows`) | none found | 0/9 |
| Pats Peak | Indy+ | its own snow report feed on wp-api.patspeak.com, as Wachusett's (`json`) | none found | 0/11, 0/30 |
| Ragged | Indy+ | mountain report, lift by lift; the uphill route is left out (`rows`) | none found | 1/5 |
| Magic | Indy+ | snow report, "0 LIFTS" with no total; total = the 5 lifts listed (`open_lifts`) | none found | 0/5 |
| Peek'n Peak | Indy+ | conditions report, "0 / 9 Open Lifts" (`pattern`) | none found | 0/9, 0/26 |

### Batch 10: Ikon and Indy in North America (272), 7 Dec 2026

Rounds 15-16 read robots.txt and the home page of every uncovered Ikon resort in the US and Canada and every
uncovered Indy resort with six or more lifts (59 in all). The status, terms and feed addresses found on those pages
were then fetched, both plainly and rendered. Every entry below was read live by step 8 (18/18), and Massanutten by
step 12. None of these sites has terms against automated reading: most link no terms at all, and the terms of
Mt Washington, Red Lodge, Spirit Mountain and Butternut don't mention it. Massanutten's terms bar robots "that could
cause harm, disruption or damage"; an hourly read in lift hours does neither.

| Resort | Pass | Source | Read (lifts, trails) |
|---|---|---|---|
| Caberfae | Ikon | snow report, "LIFTS OPEN – 0/5" (`pattern`) | 0/5, 0/27 |
| Devil's Head | Ikon | snow report's lift table (`rows`) | 3/7 |
| Giants Ridge | Ikon | mountain report, status icons Open.png / Closed.png (`rows`, raw) | 3/8 |
| Butternut | Ikon | condition report's lift table (`rows`); still last season's update until it opens | 0/10 |
| SilverStar | Ikon | the lift feed its status page loads (`json`) | 0/10 |
| Big Powderhorn | Indy | mountain report (`pattern`) | 0/9, 0/47 |
| Bottineau | Indy | conditions page (`pattern`) | 0/4, 0/8 |
| Brundage | Indy | snow report, "Lifts Open 0 6" (`pattern`) | 0/6, 0/70 |
| Castle Mountain | Indy | snow report (`counts`) | 0/7, 0/120 |
| Crystal Mountain MI | Indy | mountain report (`counts`) | 0/8, 0/59 |
| Lost Trail | Indy | snow report (`pattern`) | 0/5, 0/69 |
| Mt Washington | Indy | conditions page (`pattern`) | 0/10, 0/97 |
| Powder Ridge CT | Indy | trail report lift list, tubing lift left out (`rows`) | 0/4 |
| Red Lodge | Indy | snow report (`counts`) | 3/7, 9/70 |
| Snow King | Indy | conditions page (`counts`) | 0/8, 0/41 |
| Spirit Mountain | Indy | snow report, "OPEN \| Spirit Express II" (`rows`) | 1/5 |
| Tamarack | Indy | snow report open count; total = roster's 7 (`open_lifts`) | 0/7 |
| Canaan Valley | Indy | trail report, lifts only (`counts`); still February's update until it opens | 0/6 |
| Massanutten | Indy | conditions page, built by script (`counts`, browser) | 0/7 |

### Batch 11: no-pass and Indy resorts in North America (282), 7 Dec 2026

Rounds 17-18 read robots.txt, the home page, and then the status and terms pages of 52 uncovered North American
resorts not tried before: mostly the bigger ones on no pass, plus a few Indy and Mountain Collective ones. All 52
robots.txt files allow us. Every entry below was read live by step 8 (10/10). None of these sites has terms against
automated reading: Mount St. Louis, Nashoba and the others with terms don't mention it, and the rest link none.

| Resort | Pass | Source | Read (lifts, trails) |
|---|---|---|---|
| Mount St. Louis Moonstone | | status page, "0/12 Open Lifts", "0/37 Open Slopes" (`pattern`) | 0/12, 0/37 |
| Ski Montcalm | | conditions page, "Remontées mécaniques 0 / 6" (`pattern`) | 0/6, 0/29 |
| Mont Orford | | ski conditions page, "0 /5 Remontées" (chairlifts; magic carpets counted apart) (`pattern`) | 0/5, 0/43 |
| Angel Fire | | trail and lift status page, "0 / 8 Lifts Open" (`pattern`) | 0/8, 0/96 |
| Red River | | snow report, "Lifts Open 0 of 7" (`pattern`) | 0/7, 0/64 |
| Kissing Bridge | | slope report, "Open Lifts 0 /9" (`pattern`) | 0/9, 0/39 |
| Nashoba Valley | | snow report's lift table, name, type, status (`rows`) | 0/10 |
| Powderhorn | Indy | conditions page's lift list, grouped by area (`rows`) | 0/5 |
| Wintergreen | Indy | mountain report, Ragged's layout (`rows`) | 0/6 |
| Montage | Indy | trails page's lift table (`rows`) | 0/8 |

Also readable from a plain fetch, and kept for a later batch: Little Switzerland and Nordic Mountain ("0/9 | Lifts
are open today"), Timber Ridge (Alpine Valley's layout), Diamond Peak (lifts mixed into the trail list), Rabbit Hill,
Ski Sawmill and Swain (lift lists). Sugar Bowl, Mt Rose and Snow Trails show counts or lift lists only when rendered
(browser entries; Sugar Bowl's terms address didn't answer, so its terms are unread). All ten were added in batch 12.

### Batch 12: the readable ones kept from batch 11 (292), 7 Dec 2026

The ten pages batch 11 found readable but kept back. Sugar Bowl, Mt Rose and Snow Trails turned out not to need a
browser: the counts or lift icons are in the page's HTML as fetched (the script only refreshes them). Probe round 19
read the terms not yet read: Snow Trails' and Timber Ridge's don't mention automated access; Sugar Bowl's footer link
(`/Terms`) answers 404, and Mt Rose, Swain and Ski Sawmill link no terms. robots.txt allows all ten. Each was read
live by step 8 (10/10).

| Resort | Pass | Source | Read (lifts, trails) |
|---|---|---|---|
| Sugar Bowl | Mountain Collective | conditions page, "7 /11 Lifts Open" (`pattern`) | 7/11, 92/105 |
| Mt Rose | | snow report, each lift's open.svg / closed.svg icon with its name as alt text (`rows`, raw) | 6/7 |
| Diamond Peak | | mountain report, lifts listed among the runs as "name - type" (`rows`) | 3/6 |
| Rabbit Hill | | conditions page's lift table, tubing carpet left out (`rows`) | 4/8 |
| Little Switzerland | | snow report, "0/9 Lifts are open today" (`pattern`) | 0/9, 0/19 |
| Nordic Mountain | | snow report, Little Switzerland's layout (`pattern`) | 0/7, 0/16 |
| Timber Ridge | | snow report in Alpine Valley's layout, tubing left out (`rows`) | 0/9 |
| Snow Trails | | snow report, "Lifts 0 of 11" (`pattern`) | 0/11, 0/21 |
| Ski Sawmill | Indy | ski report's lift table (`rows`) | 0/4 |
| Swain | Indy | trail report's lift table; still last season's report until it opens (`rows`) | 0/5 |

## Skipped

| Resort | Why |
|---|---|
| Purgatory, Brian Head, Arizona Snowbowl (Mountain Capital Partners), Homewood | robots.txt allows us, but their terms forbid "any robot, spider or other automatic device, process or means to access the Sites for any purpose, including monitoring" (read 7 Dec 2026) |
| Ski Apache | terms forbid "any systematic or automated data collection activities on or in relation to our website" |
| Sommet Saint-Sauveur (Domaine des Pays-d'en-Haut) | terms forbid using the site to "spider, crawl, ou gratter"; the address in the roster now leads to the snow-tubing park |
| Boreal (Powdr) | "3 /8 OPEN LIFTS" when rendered, but Powdr's terms forbid automated access (see Copper) |
| Wolf Creek, Sugar Mountain | an open-lift count with no total ("10 LIFTS OPEN"; "NUMBER OF LIFTS OPEN 0"), and the roster's count doesn't match Wolf Creek's |
| Ski Bradford, Bristol, Elk Mountain, Chicopee | the status page still shows last March's or April's report; look again once they open |
| Whitefish, Mission Ridge, Mt Baker, Welch Village, Marmot Basin | the report is written prose ("Chairs 1, 2, and 3 are scheduled to spin"), no list or counts |
| Bretton Woods, Beech, Mt Spokane, Cannonsburg, Campgaw, Kelly Canyon, Buena Vista | no status page found at the addresses tried (404, or a home page with no report); Bretton Woods' report is on Omni's site, which answers 403 |
| Sunrise Park | the site's certificate doesn't verify |
| Mt Hood Skibowl, Eagle Point | Skibowl's status page has weather only and fails in Chromium (HTTP/2 error); Eagle Point is closed for the 26/27 season |
| King Pine (removed 8 Dec 2026) | the Vicomap map feed's lift statuses don't follow the day: it read 4 of 5 lifts open in every run from 6 to 8 Dec, overnight included (04:07 UTC, 11 pm local), while all 42 of its trails read closed. The resort's own report (the frame at conditions.kingpine.com/conditions/snow-report/) answers with a SiteGround captcha ("Checking the site connection security"), as Bolton's does |
| Killington-Pico | robots.txt allows us (see batch 9), but its terms of use forbid it: users agree not to "collect information from the Services using an automated software tool" or "use automated means to access the Services" (killington.com/terms-of-use, read 7 Dec 2026) |
| Copper, Mt Bachelor, Eldora, Snowbird (Powdr) | robots.txt allows us now, but Powdr's terms (Eldora's, as Killington's) forbid "automated means to access the Services". Their `api.<resort>/api/v1/dor/agent-friendly/snow-reports` holds only the written report, no lift counts |
| Jiminy Peak, Norquay, Whitecap | terms forbid it: Jiminy "any robot, spider ... or other manual or automatic device or process to retrieve, index, 'data mine'"; Norquay "spider, crawl, or scrape"; Whitecap "any automated means to access this Site, unless specifically permitted" |
| Blue Knob, Detroit Mountain, Ski Mont Blanc, Tyrol Basin | Cloudflare challenge or SiteGround captcha |
| Mountain High | robots.txt disallows us |
| Camelback, Blue Mountain PA, Revelstoke, Bear Valley, Big White, Camp Fortune, Hoodoo, Loveland, Mt Shasta, White Pass, Wisp, Shawnee, Andes Tower Hills, Granby Ranch, Mt Hood Meadows, Norway Mountain, Snowstar, Sunburst, Ski Big Bear, Hyland Hills, Sundown, Powder Ridge MN | no lift count or list in the page as fetched or rendered (script-loaded from an address not caught, or none published); look again in season |
| Nubs Nob, Snow Valley, Paul Bunyan | page timed out or has an expired certificate |
| Bear Creek, Spring Mountain | Bear Creek's report is from March with open counts only; Spring Mountain's lift list sits on a map that may not be kept current |
| Mount Snow and ~17 other Vail resorts | already in the feed; Vail's own terrain API (`cache.snow.com/api/TerrainApi/GetTerrainStatus`) answers "There was a problem getting the terrain status report" and the page's feed is empty, so nothing to read until Vail fixes it |
| Roundtop (Vail) | the Vail reader works, but its page's feed is still empty on 7 Dec (`"Lifts":[]`); left out so the empty-feed alert doesn't fire, add when it fills |
| Mt Abram | its only lift list is on the bike park's trail status page |
| Mountain Creek | the lift list shows status as icons only; not tried further |
| Bottineau, Hunt Hollow, Holimont, Whaleback, Big Rock, Hockley Valley, Canaan Valley, Crystal Mountain MI, Buck Hill, Bromont, Marquette | rendered pages have hours or news but no lift status or counts |
| Camelback, Schuss (Shanty Creek), Caberfae, Big Snow, Granby Ranch, Spirit Mountain, Mt Washington, Gore | robots.txt refuses |
| Centre Vorlage | its only lift count is Trailforks' bike data |
| Windham, Shiga Kogen, Jungfrau, Engelberg, Aletsch Arena, Arosa Lenzerheide, Gudauri, Ishiuchi, Rosa Khutor area, Pal Arinsal, Bosco Gurin | Intermaps answers, but the feed was last changed in October or early November with every lift closed, though some of these are open: probably no longer kept up. Add when it updates |
| Ankogel, Gitschtal, Grächen, Hakuba Norikura, Heiligenblut, Hochrindl, Innerkrems, Kasberg, Mönichkirchen, Ordino Arcalis, Passo Stelvio, Ratschings-Jaufen, Simonhöhe, Togakushi, Venet, Weinebene, Diavolezza | the same: an Intermaps feed last changed before 25 November, or mostly "unknown" |
| Berwang, Hochoetz, Winterberg, Wurzeralm | the Intermaps feed's lift count is far from the roster's (another area's lifts in it, or the roster's count is off) |
| Zell am See (Schmittenhöhe), SkiWelt, Hintertux, Spieljoch, St. Moritz (Corviglia), Hörnerbahn Bolsterlang, Salzkammergut areas | the Intermaps feed covers a larger group of areas than the roster's resort (Alpin Card, all of Engadin, Tux-Finkenberg ...), or most lifts read "unknown" |
| Laax, Livigno, Bormio, Alta Badia, Val Gardena, Cortina, Val di Fassa, Andermatt, Crans-Montana, Adelboden, Gastein, Flachau, Zauchensee, Planai and ~25 more Alpine names | no Intermaps feed under any name tried (500) |
| Les 3 Vallées, Paradiski, Espace Diamant, Le Grand Domaine, Les Sybelles (Lumiplan) | Lumiplan's public map feed address (from the `ski-resort-status` package) now answers every map with the same web-app page, no data |
| Boreal, Shawnee, SilverStar, Falls Creek | their status APIs (from Liftie) are on hosts whose robots.txt refused us (before the batch 9 robots fix; worth retrying) |
| Whiteface, Gore, Belleayre (ORDA), Smugglers' Notch | Cloudflare's "Just a moment..." challenge answers our requests, robots.txt included (7 Dec 2026) |
| Bolton Valley | its report frame (snow.boltonvalley.com) answers with a SiteGround captcha; the main site's robots.txt allows us |
| McIntyre | Imunify360 bot protection: "Access denied ... IPs used for automation should be whitelisted" |
| Berkshire East | its lift and trail status widget reads "Display Sync License Expired" |
| Bousquet | the status table prints every state for every lift (styled on and off), and still shows spring conditions |
| Catamount, Snow Ridge | no lift status before opening day ("The daily snow report starts on opening day"); look again once open |
| Mohawk, Titus | conditions only as a downloadable report or a weekly chair schedule |
| Laurel Mountain (Vail) | its lift and terrain status address now redirects to a conditions page with no feed |
| Villars-Diablerets, Gstaad, Arosa, Belalp, Brigels, Crans-Montana, Ovronnaz, Toggenburg (Infosnow) | the page has no count, counts per sector only, or covers part of the roster's area (Arosa without Lenzerheide); Gstaad is read from Intermaps |
| Perisher, Serfaus-Fiss-Ladis, Cervinia | the page has counts but no total (Perisher: "Open: 0, Closed: 45"), or a bare "33/38" with no label, or "0 di 0" lifts |
| Tyrol Basin | Alpine Media widget reads, but still shows the 17 March report (2 of 6 open) while the hill says it hasn't opened; add when it's updated |

## Notes

- The link the app opens ("Show what's open") is each entry's `url` in status.json. For readers that fetch a data
  feed (Intermaps, reportpal, resorts' own APIs) that was the feed's address: 95 resorts linked to raw JSON or a
  refresh script. Since 7 Dec a source's `page` is the link whenever it has one (`collect.run`). Probe rounds 20-22
  found the resort's own lift or snow report page for 66 of them; 28 link the resort's home page because no status
  page was found (most build their menus in script or answer slowly): bergeralm, big-sky, brandnertal-brand-burserberg, braunwald, cari, damuls-mellau-faschina, diedamskopf, forni-di-sopra, grebenzen, kitzsteinhorn, klippitztorl, kreischberg, lachtal, lauchernalp, mayrhofen, nauders, obertauern, ofterschwang-gunzesried, piancavallo, riesneralm, saalbach, sappada, schladming, sulden, turracher-hohe, weissensee, zoncolan, and
  Davos Klosters. Tarvisio still links its feed (its sites timed out). The Infosnow entries keep their Infosnow page,
  a readable lift list; the resort's own site is under `site`.

- `terrain-status` runs from 11:00 to 05:59 UTC (`7,37 0-5,11-23`), so it misses the European morning (07:00-11:00
  local) when the Alpine lifts open. The app keeps the day's most lifts seen open (`liftsPeak`), but a morning
  reading would be fresher; widening the hours (and the `lapin-cron` Worker's schedule) is Blake's call.
- The collector reads six sources at a time; the repo is public, so its Actions minutes cost nothing.

- About 20 Vail resorts read "feed lists no lifts yet" on 5 Dec (Mount Snow, Hunter, Stevens Pass, Seven Springs ...).
  These count as live (the reader is there) but show nothing until Vail fills its page's feed.
