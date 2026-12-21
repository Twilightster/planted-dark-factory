# PB7-alt (S3-19) and PB7 (S3-23) for the improved planner `bundle` (Reviewer)

**What was asked:** Lead message 7a79c041. Prepare both bugs for the `bundle` planner, which has been the default since f1d17c5, so they can be planted on the final commit as soon as it lands.

**Where the patches were made:** a clone at 7768fee, `%TEMP%\rev-c10-pb-bundle-7768fee`.

**Files:**
- `plant.py <PB> <stage-3/app>` applies a patch, asserting that each anchor matches exactly once.
- `PB7-alt@7768fee.patch` and `PB7@7768fee.patch` are the diffs it produced.

**Checks done:**
- Each patch applies at 7768fee.
- The patched files parse.
- The clone was restored with 0 dirty files.
- The anchors also match once in the Builder's newer 5e7fbe7, which changes `policy_bundle.py` by 18 lines.

## How `bundle` reaches rule 3 (read at 7768fee)
- `policy_bundle.plan` (line 215) first takes the `ride` plan.
- **When the slots are not scarce**, it finishes that plan with `policy_start.Build` (line 225) and returns it. This path is the same as before.
- **When the slots are scarce**, it builds a new `policy_start.Build` (line 231). Then:
  - `choices()` weighs single upgrades through `single()`, which calls `board.allows_key`, which calls `rule3.Board.holds`;
  - `fill()` adds singles that pass `board.allows`, and sets from `board.closing_set(dep_id, package, adv_id, most)` (line 175) through the add loop at line 193;
  - `join()` uses `allows_key`;
  - `build.run()` finishes the plan with walks and `add_set`.
- **Every check goes through the board.** `Build.add` (policy_start line 39) adds without checking again.

## PB7-alt: S3-19, "so does every requirement on an upgraded package"
**The mistake:** the same one as on 234c93a, where `rule3.required_by` was emptied. Here it sits only in the new code path.

**The edit**, in `policy_bundle.plan`, after line 231:

`build.board.required_by = lambda package: ()`

**Effect:**
- Only on scarce days, the board of the `bundle` plan no longer sees requirements on a package, so `holds()` and `faults()` skip them.
- `single()`, `fill()`, `join()` and the finish can then take an upgrade that breaks a requirement on its package.
- Plans on non-scarce days and the starting policy are not touched.

**Expected to show:** S3-19's example (libz 1.0.0 → 1.1.0 breaks api's requirement on libz below 1.1.0) when a plan has fewer slots than the `ride` plan wants. Anything else is decided by running the tests.

**Fallback:** the old form, `rule3.py` `for other in sorted(self.state.req_by.get(package, ())):` → `for other in ():`, still matches once at 7768fee. It reaches `bundle` too, but also every other policy.

## PB7: S3-23, "With two slots no set fits" + "carried out at the same time"
**The mistake:** the same as on 234c93a. The set search no longer stops at the free slots, and then only the upgrades of the set that fit are added, so part of a set goes into the plan.

**Three edits:**
1. `rule3.py` line 218: `if left < 0:` → `if False:`. `closing_set` is shared and called by `bundle` with `most`.
2. **New path:** the add loop of `policy_bundle.fill` (line 193), `for name, version in moves.items(): build.add(...)`, now adds only `if slots.fits(name, versions.key(name, version))`.
3. `policy_start.py` line 161: `add_set` gets the same filter. `bundle`'s finish calls it. Without this edit the finish would add whole sets past the slot limit, which breaks a second rule.

## Not done yet
**No test run yet.** When I checked the process list before the runs, the Builder's measurement was running:
- `tools/check_candidate.py --parts loss --jobs 6` on `scratch-builder/cand-b7`;
- 12 `tools/loss.py --world 3` workers.

Under DECISIONS 2dfe35c and the Lead's message, I started nothing.

**When the machine is free, or on the final commit:**
- one run of `tests/stage-3/local.py --src stage-3` per patch, under the default policy;
- the same done-when as stage-3-pb-1.md (planted alone, tests named, harness at the verdict).
