# Lapin site

Public pages for Lapin ("Lapin: Ski Pass & Resort Log"), the Burrow Works ski pass app (earlier names Lift Days and
Corduroy), served by GitHub Pages from `main`.

- `privacy-policy.md`: the app's privacy policy, at `/privacy-policy`. It's a copy of `docs/privacy-policy.md` in
  the (private) app repo `burrow-works/Lapin`, which is the source; change it there first, then copy it here.
- `resorts.json`: the resort list and pass rules the app downloads (at most once a day) from
  `https://raw.githubusercontent.com/burrow-works/lapin-site/main/resorts.json` (0.70 and later; earlier builds use
  the old `Rampagingpuffin/lift-days-site` address, which GitHub redirects here), so roster fixes reach phones
  without an app update. It's a copy of `app/src/main/assets/resorts.json` built by `tools/build_roster.py` in the app
  repo. Apps install it only when its `version` is higher than theirs, its `format` is one they read, and it passes
  their checks (`RosterFile.replaces`); otherwise they keep what they have. Bump `VERSION` in `build_roster.py` for
  every change.
- `slopes/<id>.geojson` (0.99): every resort's trail map, its runs and lifts from OpenSkiData (ODbL), one small file each.
  They used to ship inside the app; with every lift-served hill in the US and Canada (backlog #45) there are too many, so
  the app downloads one from `https://raw.githubusercontent.com/burrow-works/lapin-site/main/slopes/<id>.geojson` the
  first time a resort's map, page or a day there opens, and keeps it. Copies of `tools/slopes/` in the app repo, written by
  `tools/build_slopes.py`; the roster's `trailMap` says which resorts have one. Push changed files here with the roster.
- `context/<id>.json.gz` (0.89): each mapped resort's map-background pack (woods, roads, contours, base areas, the town),
  from `tools/build_context.py`.
- `views/<id>.webp` and `views/<id>.json.gz` (0.109): each mapped resort's painted 3D view (about 70 KB) and its
  projection grid (about 12 KB: where each point of a lattice over the resort lands in the picture, and whether a
  ridge hides it), from `tools/render_views.py` in the app repo. The app downloads a resort's pair the first time its
  3D view or a 3D replay there opens, then keeps it. Added in batches as the renders finish; a resort without a pair
  yet simply shows no view.

## Lift status (open lifts today)

- `.github/terrain/collect.py`, run by `terrain-status.yml` every 30 minutes, November to April, reads each resort in
  `.github/terrain/sources.json` from its own published status and writes `status.json` to the `terrain` branch, which
  the app reads (Best bets uses the share of lifts turning). `browse.py`, run by `terrain-browser.yml` hourly, reads the
  pages built by script in headless Chromium, only in each resort's lift hours, and saves its readings on the
  `terrain-browser` branch; `collect.py` carries the last one. Both run on GitHub's free Actions time (public repo).
- **Runs beside lifts (Dec 2026):** a resort whose reader gives lifts only can name a second reader for its runs in
  its `runs` entry in `sources.json` (kind, url and that kind's options; kind and url default to the resort's). The
  app shows "8 of 27 lifts · 57 of 140 runs" and lists the open runs by name where the feed names them.
- **Readings held back (Dec 2026):** a reading that doesn't add up goes to `doubted` in `status.json` (with why)
  instead of `resorts`, so the app shows no live status for it: lifts open with every run closed; runs open in the
  middle of the ski day with no lift run today; or, from 10 am local, a report not updated today.
- **Open, closed or unknown (Dec 2026):** every entry in `resorts`, `doubted` and `unread` (resorts with a source
  but no reading to show) carries `state`. `open` / `closed` only from a reading of the resort's current ski day (its
  own report says so today; `open` means open today, as many reports keep the day's statuses after hours);
  everything else is `unknown` with `why`: a reading from an earlier day, a reading held back, or no reading. A roster
  resort in none of these has no source, so it is unknown too. The app should say "not open" only for `closed`, and
  never infer it from opening dates or hours, which resorts often move.
- **Lifts that don't mean skiing (Dec 2026):** a lift named in a source's `access` (a valley lift that carries
  walkers, a race-day-only lift) counts as open only while a run is open, whatever the reader; in Vail's feed a lift
  on hold counts only while a run is open (a wind hold before opening reads as closed).
- **Daily check:** `terrain-check.yml` runs `.github/terrain/check.py` at 10 am in the Alps, the East and the West and
  keeps one issue (label `terrain-check`) listing what needs a look: readings held back, lifts open with no run count,
  and readers failing on the last run. It is closed when the list is empty. `alert.py` (label `terrain-broken`) still
  opens its own issue for readers failing two days or more.
- **Before each season (late October):** GitHub turns off scheduled workflows in a public repo after 60 days with no
  activity, and these stop pushing from May to October. Check under Actions that terrain-status, terrain-browser and
  terrain-check are enabled (re-enable them if not), or start each once by hand.
