# Live lift status: coverage

Which resorts Lapin can show live open/closed lifts for (`.github/terrain/sources.json`, read every 30 minutes by
`terrain-status`; script-built pages hourly in lift hours by `terrain-browser`). Kept up to date batch by batch.

**Live** = a reader in `sources.json`. **Total** = the roster's downhill resorts in the US and Canada (705; 288 of
them on a pass). Cross-country and sightseeing-only areas aren't counted. Resorts abroad aren't counted yet.

| | Live / total | On a pass |
|---|---|---|
| main before this work (5 Dec 2026) | 116 / 705 | |
| + PR #7 (resorts' own JSON feeds, hourly browser reader) | 130 / 705 | 111 / 288 |
| + batch 1 | 136 / 705 | 117 / 288 |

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

## Skipped

| Resort | Why |
|---|---|
| Killington-Pico, Copper, Mt Bachelor, Eldora, Snowbird (Powdr) | robots.txt refuses on the resorts' sites and on their `api.` hosts |
| Tyrol Basin | Alpine Media widget reads, but still shows the 17 March report (2 of 6 open) while the hill says it hasn't opened; add when it's updated |

## Notes

- About 20 Vail resorts read "feed lists no lifts yet" on 5 Dec (Mount Snow, Hunter, Stevens Pass, Seven Springs ...).
  These count as live (the reader is there) but show nothing until Vail fills its page's feed.
