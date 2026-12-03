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
- **Before each season (late October):** GitHub turns off scheduled workflows in a public repo after 60 days with no
  activity, and these stop pushing from May to October. Check under Actions that terrain-status and terrain-browser
  are enabled (re-enable them if not), or start each once by hand.
