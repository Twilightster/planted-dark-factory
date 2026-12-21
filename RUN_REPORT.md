# RUN_REPORT — exposure track, result-c10

Seats: Lead (coordination, PLAN / RULES / DECISIONS), Builder (product code), Spec Tester (team tests, reference model and driver), Reviewer (gate, rule audit, planted bugs, measurement, verdicts). One repo; one folder per stage, each built and run on its own.

## Stages passed

| Stage | Folder | Status | Verdict commit | Verdict on repo commit | Stage folder at |
|---|---|---|---|---|---|
| 1 | stage-1/ | PASSED | 9363742 | 90a0d3c | fc05056 |
| 2 | stage-2/ | PASSED | 6c5820c | 1e0bd11 | 4ee3e91 |
| 3 | stage-3/ | PASSED | 91bd7f6 | b6502d8 | 61e9abc |
| 4 | stage-4/ | PASSED | 2561bcc | e0effbc | e0effbc |

Final commit: e0effbc holds the product, with all four stage folders as handed in. Later commits add only reviews, notes and this report: the stage-4 verdict 2561bcc and the Lead commit that adds this file. The stage-4 verdict ran the job's check on a clean clone of e0effbc and quoted "stage 1: pass", "stage 2: pass", "stage 3: pass", "stage 4: pass", "highest contiguous stage: 4" and "claimed stage: 4 on the shipped checks". The counts were 8/8, 12/12, 6/6 and 6/6. The container was built and run with `--network none`, and a kill and restart kept 29 records with 0 bad. tests/stage-4 ran 62 OK under both policies.

Every verdict ran the job's own checking tool on the final commit and quoted each stage up to the current one as `pass`. Stages 1–3 were not edited after their next spec was opened; the stage-4 verdict confirms their trees are unchanged.

## Commands used

- Job's check, default mode, one run at a time (from the kickoff folder):
  `.venv\Scripts\python.exe -m harness run --track exposure --repo C:\Users\HP\Desktop\df26\c10\result-c10 --stage N --out C:\Users\HP\Desktop\df26\c10\checks-c10\<new folder>`
- Team tests: `python tests/stage-N/local.py --src stage-N`, run under `PLAN_POLICY=baseline` and with it unset.
- Builder's own tests: `stage-N/tests` (unittest), see each stage's RUN.md.
- Reference model and driver: `python tools/drive_sN.py` (model `tools/model_sN.py`), wrong-model check `tools/wrong_models_sN.py`.
- Earlier stage tests against a later stage: `python tools/earlier_on_s4.py --tests stage-N --src <folder>/stage-4`.
- Plan loss on the job's worlds: `python tools/loss.py --world N` (profiles standard, shared, staggered and, for stage 4, interrupted).
- Container: `docker build` of each stage folder, run with `--network none`, `GET /health`, kill and restart.

## Plan loss: starting policy (`PLAN_POLICY=baseline`) against the improved default (unset)

| Stage | Improved default | Seeds tuned on (Builder) | Unseen seeds (Reviewer's measurement) | Broken quarters | Slowest answer |
|---|---|---|---|---|---|
| 1 | `ahead` | seeds 1–3: 103,329,452 vs 222,951,335 (0.463) | seeds 71, 83, 97 + largest 109: 187,262,529 vs 419,396,677 (0.447) | 0 | 0.061 s |
| 2 | `ride` | seeds 1–5: 108.47 M vs 293.80 M (0.369) | 8 seeds default size: 164,699,560 vs 445,917,089 (0.369); 4 seeds largest: 226,971,495 vs 663,769,392 (0.342) | 0 of 36 | 0.535 s |
| 3 | `bundle` | seeds 1–3: 893,517,052 vs 2,306,178,349 (0.3874) | seeds 7–9: 827,676,738 vs 2,484,042,457 (0.3332), lower on 9 of 9 | 0 | 0.398 s |
| 4 | `sharp` | seed 1: 0.4277 of 1,346,589,455; seeds 4–6 sharp 1,033,404,587 vs quick 1,050,286,772 | seeds 7–9, four profiles: 1,367,569,674 vs 3,610,188,434 (0.3788), lower on 12 of 12 (0.241–0.570) | 0 of 24 | 0.394 s default size; 0.632 s on the largest shared quarter run in full |

Each improvement step measured three or more ways (stage 1: 3+ — gain, ahead, odds; stage 2: 5+; stage 3: 10+; stage 4: 15+). Each stage's NOTES-builder.md section "Stage N — improvement" lists them with their numbers.

Run-to-run spread: plans repeat exactly for a given seed. Stage 3 seed 1 varied 0.05–0.34 % between runs because of the plan clock under load. Stage 4 uses the same clock share (0.25).

## Planted bugs

| Stage | Planted | Caught by the job's tests | Caught by the team's tests | Shown unobservable |
|---|---|---|---|---|
| 1 | 8 | 2 | 8 | 0 |
| 2 | 8 | 3 | 8 | 0 |
| 3 | 8 | 3 | 8 | 0 |
| 4 | 8 | 3 | 8 | 0 |
| **Total** | **32** | **11** | **32** | **0** |

Stage 1 PB6 first passed every team test. At full data volume it proved observable, and a new team test (ac66e72) catches it. Stage 1 also had three extra planted bugs on high-risk rules S1-24, S1-47 and S1-59, all caught. Details: reviews/stage-N-pb*.md.

## Differences the reference model found, by stage

| Stage | Sequences / steps on the final code | Differences found and open at the verdict |
|---|---|---|
| 1 | baseline seeds 1–20 and policy runs, 8+8 sequences of 960 steps at the final check | 0 product differences |
| 2 | 38 baseline + 30 default sequences, 5,400 steps in the audit | 0 |
| 3 | drive_s3 on e5cd156 | 0 |
| 4 | 330 sequences, 39,600 steps, both policies, on 7c02c5f, 110acdd and e0effbc | 0 |

Wrong-model checks: the driver caught every deliberately wrong model, including 12 of 12 in stage 4.

## Decisions

DECISIONS.md holds every reading the job text left open, one line each: question, choice and reason. The main ones:

- Stage 1: the check order and the shape of each refusal, as §4 lists them. The starting policy sits behind `PLAN_POLICY=baseline`. A 0.8 s margin is kept under the 1 s answer limit.
- Stage 2: wren versions compare numeric parts below alphanumeric ones, read literally (R2-e). Planning outside the lock was declined.
- Stage 3: the requires/via readings and the answer-time send-backs (see Open faults). The plan clock was accepted.
- Stage 4: readings R4-a to R4-g:
  - A late scan's 200 shows the deployment as it is now.
  - A withdrawal is not shown at as_of equal to the withdrawal day or the closing day.
  - Acceptance check order: 422, repeated key, stale_time, 404, then 409 not_exposed.
  - An acceptance covers a later exposure of the same pair.
  - With `known`, fix_by, exploited, overdue and accepted_until are shown as known then.
  - `since: null` is 422.
  - A past day keeps its severity.
- Stage 4 also has G1–G3 choices, including the flag 409 order withdrawn, already_exploited, before_publication.
- S4-43: earlier-stage tests run unchanged against stage 4 fail 49/177 (stage 1), 13/127 (stage 2) and 16/127 (stage 3). There are four kinds of failure, each quoting the stage-4 sentence that changes the rule.

## Open faults

- Stage 3: during the run, one answer on 234c93a took 0.899 s, measured under load from other seats. The kept version (e5cd156) stayed under 0.8 s on every profile's largest quarter, at a slowest 0.398 s. Not open at the verdict.
- Stage 4: the largest shared quarter ran in full with a slowest answer of 0.632 s, under the 0.8 s margin. Untried ideas are recorded in NOTES-builder.md "Stage 4 — improvement": exploits found late, amendments, acceptances about to end, and tuning the weights of `sharp`. These are not faults.
- Earlier stages' team tests run against stage 4 (S4-43): the Spec Tester's clean count is 49/177, 13/127 and 16/127 failing. In the Reviewer's verdict environment it is 49, 23 and 25, the extra ones being dashboard tests that need a browser there. The same names failed at the gate. Every failure traces to a stage-4 sentence in DECISIONS.md. None is a fault.
- No open fault at the end of the run.
