# Reviewer dry run: dashboard planted bugs on ad7e5f9, tests frozen at bae31f7

**Result:** test_05_dashboard caught all 5 bugs at both widths (390 and 1280). Bug 3 was planted as two separate patches, D3a and D3b. My cross-check tool, `tools/dash_check.py`, caught 4 of the 5. It missed D4 because it never tries a wrong token after a good open. Nothing goes to the Spec Tester.

**How it was run:**
- Bugged copy: a scratch clone at ad7e5f9 (`%TEMP%\rev-c10-s2-pbdry-ad7e5f9`).
- For each patch: apply it, run `python <frozen>/tests/stage-2/local.py --src <clone>/stage-2 --pattern "test_05*.py"`, then restore with `git checkout -- stage-2`. 0 files were dirty after every restore.
- Suite: `git archive bae31f7 tests` into `%TEMP%\rev-c10-tests-bae31f7`.
- The cross-check is `tools/dash_check.py --setup --widths 1280,390`, started through `reviews/stage-2-raw/audit-g3/run_dash.py`. It uses port 18471, a fresh data folder, and stops the service by its process number.
- Patches: `reviews/stage-2-pb/D*.patch`, built by `make_patches_dash.py`. Every patch edits only `stage-2/app/dashboard/page.js`.
- Raw output is in `reviews/stage-2-pb/raw-dash/`: `<bug>-test05-full.txt` and `<bug>-dash.out`.
- Nothing was committed to `stage-2/`.
- PLAN_POLICY was unset. The page is the same under either policy.

**Control runs, no bug planted:**
- test_05: Ran 7, OK.
- dash_check: 70 checks, 0 failed.

## Results by bug

### D1: the empty option sends `?ecosystem=`
- **Planted slip:** the read always appends `"&ecosystem=" + encodeURIComponent(chosen)`.
- **test_05 at bae31f7:** FAILED, failures=12. Six tests fail at both widths: controls/before-open, open, another token, choosing an ecosystem, first 50, and refresh. The service refuses the empty parameter, so the page never shows the fleet.
- **dash_check:** caught, 30 of 58 checks failed. D6, D8 and D9 failed at both widths: summary and rows empty.

### D2: overdue ranked above exploited in `-state`
- **Planted slip:** `state = e.overdue ? "overdue" : e.exploited ? ...`
- **test_05 at bae31f7:** FAILED, failures=2. Caught by test_refresh_reads_again_and_keeps_token_and_filter, at 390 and 1280.
- **dash_check:** caught, 6 of 70 checks failed. D8 row fields failed at both widths: `d01/W1-state` reads `overdue` where `exploited` is wanted.

### D3a: rows cut at 49
- **Planted slip:** `list.exposures.slice(0, ROWS - 1)`
- **test_05 at bae31f7:** FAILED, failures=2. Caught by test_the_first_50_exposures_of_the_chosen_ecosystem_in_order, at 390 and 1280.
- **dash_check:** caught, 20 of 70 checks failed. D8 and D9 at both widths: the page shows 49 rows where the API gives 50.

### D3b: rows cut at 51
- **Planted slip:** the page asks for `limit=51` and shows 51 rows.
- **test_05 at bae31f7:** FAILED, failures=2. Caught by test_the_first_50_exposures_of_the_chosen_ecosystem_in_order, at 390 and 1280.
- **dash_check:** caught, 10 of 65 checks failed. D8 and D9 at both widths: the page shows 51 rows where the API gives 50.

### D4: summary stays visible after a failed open that follows a good one
- **Planted slip:** `close()` no longer hides `#fleet` or clears the five figures.
- **test_05 at bae31f7:** FAILED, failures=2. Caught by test_another_token_shows_the_error_and_nothing_of_the_fleet, at 390 and 1280.
- **dash_check:** **not caught**, 70 checks, 0 failed. The tool tries the wrong token only before a good open. This is a limit of my tool, not a test gap.

## Notes
- The D1 dash_check run was cut short by my own 95 s limit, so the 390 px flow ended with "Target crashed". It had already failed at 1280 px.
- The 390 px flow in the D3b dash_check run ended on a client-side socket error (WinError 10048, the address was already in use) after its failures had been recorded.
- Both are faults in how I ran the tool, not in the product. After the runs, no process of mine was left and port 18471 was free.
