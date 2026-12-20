# Reviewer early audit: stage 2, group 3 (Dashboard, stage-1 import) on ad7e5f9

## (a) Dashboard: tools/dash_check.py --setup at 1280 and 390 px
**Result: 70 checks, 0 failed** (`reviews/stage-2-raw/audit-g3/dash-ad7e5f9.out`).

**How it was run:**
- Fresh clone at ad7e5f9 (`%TEMP%\rev-c10-s2-g3-ad7e5f9`).
- `run_dash.py` started `stage-2/` from source on port 18471 with a fresh DATA_DIR, through Popen. It ran the tool with the kickoff venv's Playwright Chromium, then stopped the service by PID. Port 18471 was free afterwards.
- The tool reset the service and built 72 exposures in four ecosystems, 60 of them heron.

**Pictures:** `reviews/stage-2-raw/audit-g3/shots-ad7e5f9/`. There are five states at each width:
- `1280-1-before-open.png`, `1280-2-wrong-token.png`, `1280-3-open.png`, `1280-4-filter-heron.png`, `1280-5-after-refresh.png`
- the same five names with `390-` in front.

**Measured:**

| | 1280 px | 390 px |
|---|---|---|
| Sideways scroll (scrollWidth = clientWidth) | none, every state | none, every state |
| Page height, open | 2587 | 4094 (1.6× the wide page) |
| Worst text contrast | 5.59:1 | 5.59:1 |
| Token input | labelled; focus shows a solid 3px outline | labelled; focus shows a solid 3px outline |

**Looked at as a whole (1280-3-open and 390-3-open):**
- Wide: a heading, a token card, five summary cards, then a table with named columns (Deployment, Advisory, Package, Version, Fix by day, State) and a coloured state badge. Under the table, a line says these are the first 50 and that there are more.
- Narrow: the same content as stacked cards. Fix-by is labelled "due day"; the advisory and version show without labels. This is noted, not failed: every value is on the page and the wide view names the columns.
- Neither screen looks unfinished or unbalanced.
- The 390 pass shows day 11, because the 1280 pass marked H1 exploited at day 11 before its refresh. The tool compared every value with the API at the moment it read it.
