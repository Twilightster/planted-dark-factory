# tools/plan_check_s3.py — proof on the stage-3 "Plans" example

- The checker was written from spec/stage-3.md "Plans", with §1 rule 3 and the stage-2 "Plans", "Yanks" and "Freezes" sentences it builds on. It takes version orders from tools/model_s2.py and reads no product code.
- Usage: `python tools/plan_check_s3.py EXPORT.json PLAN.json` prints LAWFUL or `BROKEN <first rule>`. It exits 0 or 1.
- Order of checks: rule 3 s1, then s2, then s3 (each deployment's upgrades together), then rule 4. For rule 4 it searches, per deployment, for a set that rule 3 lets be added to the plan together. The search is depth-first, branching on the other end of the first broken requirement, and stops after 200,000 nodes with "undecided".
- The proof (`prove_example.py`, output in `proof.txt`) builds the example on the group-1 service from source, at f3fadbb, in a frozen clone, on port 18481. It used only API calls, then took `GET /_test/export` (`export-example.json`). It judges 10 hand-written plans: **10 PASS, FAILED 0**. The three the Lead named:
  - with 3 slots, the triple is LAWFUL;
  - with 3 slots, `[]` breaks rule 4, and the witness is the triple;
  - with 2 slots, `[]` is LAWFUL;
  - with libz 2.0.0 in the triple, rule 3 s3 is broken (worker 2.0.0's range); adding libz 2.0.0 as a fourth upgrade breaks rule 3 s2.
- INFO only: the f3fadbb service (stage-2 planner, before group 2) plans libz 2.0.0 alone at 3 slots. The checker says rule 3 s3 (api 1.0.0's range), as expected before group 2.
