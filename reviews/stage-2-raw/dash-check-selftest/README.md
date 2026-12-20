# Self-test of tools/dash_check.py (no product code involved)

`run_selftest.py <kickoff venv python> 18471` runs the tool against `mock_dash.py`, a stand-in page with fixed data. The mock has one correct mode and three bugged modes. Each mock is started and stopped by its PID.

| Mode | Planted fault | Tool result |
|---|---|---|
| good | none | 70 checks, 0 failed (good.txt; pictures in shots-good/) |
| nofilter | the select is ignored, so it always shows the first 50 of every ecosystem | 18 failed: D8 for plain/wren/heron/crane, D9 (nofilter.txt) |
| early | summary-day shows "0" before open | 2 failed: D4 at 1280 and 390 (early.txt) |
| wrongstate | overdue ranked above exploited | 6 failed: the D8 row fields (wrongstate.txt) |

Not yet exercised: `--setup` builds its fleet through the stage 2 API (ecosystems, POST /advisories/H1/exploited), so it first runs once the Builder's group 3 lands.
