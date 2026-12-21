# FACTORY

**Team Factory Fortune · entry "Planted" · track Exposure**

This file and `mandates/` are enough to stand the factory up on another problem. It gives the
seats, the setup commands, how a stage flows, each design choice with its reason and cost, what
we tried that failed, how a bad result is caught and recovered from, and the measured time and
spend of the submitted run.

The submitted run is the room "Exposure c10" (`room.json`): 20 December 2026 18:07 UTC to
21 December 07:16 UTC. Four stages, one human message (the dispatch), no approval, no rerun.

## The idea

- **No seat's word is proof.** A rule of the job text is done when two seats that worked apart
  agree on an example of it and a test checks that example.
- **Bugs are planted on purpose.** For the rules where a small slip changes the result, the
  Reviewer plants a bug that breaks exactly one rule. The rule is done only when a test catches
  it. A bug that survives is a missing test, and the test is written before the stage closes.
- **Nobody outside the room is asked.** The Lead rules on every unclear sentence in one line of
  `DECISIONS.md` and the work goes on.

## Seats

Four model seats and one program seat share one BAND room and one git repository.

| Seat | Harness | Model | Effort | Owns |
|---|---|---|---|---|
| Lead | Claude Code | claude-opus-5-5 | high | The plan, pasting each stage's text into the room, rulings (`DECISIONS.md`), the rule ledger (`RULES.md`), who holds what, opening and closing a stage, `RUN_REPORT.md`. Writes no code and no tests. |
| Builder | Claude Code | claude-fable-5-2 | high | All product code, its unit tests, the container build, `RUN.md`, and the improvement step. Never opens the source of the tests that came with the job. |
| Spec Tester | Claude Code | claude-fable-5-2 | high | Acceptance tests written from the job text before it sees product code, a slow reference model, and a seeded driver that sends the same calls to model and service and compares. |
| Reviewer | Claude Code | claude-opus-5-5 | high | The gate from a clean clone with the network off, the rule-by-rule audit, the planted bugs, the measurements, the verdict. Fixes nothing and edits no test. |
| Timekeeper | watch program, no model | none | – | Restarts a disconnected seat, interrupts a turn with no commit for 60 working minutes, nudges when the whole room has been silent for 45 minutes. It posted nothing in the submitted run. |

Every mandate has the same four parts: *Owns*, *Picks up work*, *Passes work on*, *Says no
when*. None names an endpoint, a field, a status code or any other term of this track;
`harness check` confirms it.

## Stand it up

We ran on one Windows 11 laptop with BAND 0.6.3, Claude Code 2.1.322, git, Docker Desktop and
Python 3.13. Nothing in the factory depends on Windows.

1. Make an empty git repository for the result and an empty folder for check output. Use a new
   folder for every run: the harness keeps memory per working folder, and a new folder starts
   with none.
2. Set `CLAUDE_CODE_AUTO_COMPACT_WINDOW=200000` in the user environment, then restart BAND. The
   BAND daemon reads the environment only when it starts.
3. Create the four model seats. One command each; only the name, handle, author, model and
   mandate file change:

   ```
   band agent create --name "Lead" --handle lead --session lead --cwd <result repo> \
     --transport claude-code-cli --runtime-auth subscription --runtime-model opus \
     --claude-permission-mode bypassPermissions --claude-context-mode local_config \
     --claude-disallowed-tool Skill --claude-disallowed-tool WebSearch \
     --runtime-env CLAUDE_CODE_AUTO_COMPACT_WINDOW \
     --git-author-name "Lead" --git-author-email lead@factory.local \
     --instructions-file mandates/lead.md
   ```

   The Builder and the Spec Tester take `--runtime-model claude-fable-5-2 --runtime-effort high`
   instead of `--runtime-model opus`. The scripts we ran are in `watch/setup/`.

4. Create one more BAND agent named Timekeeper with no model behind it (ours was made in BAND
   Desktop) and run `band reclaim --as <owner>/timekeeper` once, so the watch program can
   speak as that seat.
5. Create one room holding the four seats and the Timekeeper.
6. Start the watch program and leave it running:

   ```
   python watch/factory_watch_v12.py --room <room id> --repo <result repo> --owner <owner> \
     --seats lead,spec-tester,builder,reviewer --lead lead --sender timekeeper \
     --quiet 12 --escalate 15 --commit-stall 60 --silent-nudge 45 --log watch.log
   ```

7. Post one message that tags the Lead: what to build, where each stage's text is, the folder
   layout, the command that runs the job's checks, the sentence "Nobody will answer questions
   during the run", and "Finish with RUN_REPORT.md". Ours is the first message in `room.json`.
   Then type nothing else.

To point the factory at a different problem, change only the message in step 7.

## How a stage flows

1. **Open.** The Lead opens the stage's text only now, pastes it into the room word for word in
   numbered parts, writes the done-when lines, and tags the Builder, the Spec Tester and the
   Reviewer in the same message.
2. **Two readings.** The Spec Tester writes one row per rule in `RULES.md` with a worked
   example, then the tests. The Builder writes its own example for each rule before coding it,
   without reading the Spec Tester's. Where the two examples differ, the sentence can be read
   two ways: the Lead rules and records the ruling.
3. **Build in groups.** The Builder delivers up to six rules per group and commits at least
   every fifteen minutes. Beside it the Spec Tester writes the reference model and the driver.
   The Reviewer meanwhile prepares its audit list and its planted bugs without opening product
   code.
4. **Gate.** The Reviewer clones the repository into a new folder, builds the container with
   the network off, runs every suite and the job's checking tool, kills and restarts the
   service.
5. **Audit and improvement, side by side.** The Reviewer probes every rule against the running
   service, naming the sentence each probe tests. In the same turn the Lead gives the Builder a
   ninety-minute box to beat the plain starting point the text describes. The Builder first
   plays the starting version and writes down where its loss comes from, then measures three
   or more ways of different kinds with the tool the job provides, and before the box ends
   compares the two best on inputs no seat has used.
6. **Planted bugs.** One small bug per high-risk rule, four per message. For each bug the
   Reviewer records whether the tests that came with the job caught it and whether the team's
   tests did.
7. **Measure.** The Reviewer measures the improved version and the starting version itself, on
   inputs it picks, including the largest size the text allows.
8. **Verdict.** One file with a pass or fail line per rule. The Lead closes the stage, copies
   the folder and opens the next text.

A finished stage folder is never edited again. Every later build must still pass each earlier
stage's tests, run unchanged from that stage's folder; a test may fail only where the later
text changes the rule, and each such case is one line in `DECISIONS.md` quoting the sentence.

## Design choices, reasons and cost

| Choice | Reason | Cost, measured |
|---|---|---|
| Acceptance tests written from the text by a seat that has not seen the code | The checks that come with a job are a small sample. In the submitted run they caught 11 of 32 planted bugs; the team's tests caught 32 of 32. | A second full reading of every stage: 100 commits and 1,046 tool calls by the Spec Tester. |
| A reference model and a seeded driver | It finds faults no hand-written test asks about. In run c8 it found two stage-4 product faults that every suite had passed. In the submitted run it replayed 39,600 steps against the stage-4 service with no difference left at the verdict, and it caught 12 of 12 deliberately wrong models. | A second implementation of every stage to write and keep right; its own faults and second readings of the text come back to the Lead to rule on. |
| Planted bugs before a rule counts as done | A passing suite says nothing about what it does not test. | The review is the critical path: the Reviewer was the only seat in a turn for 2 h 02 min of the run. |
| Review in four committed steps (gate, audit, planted bugs, verdict) | A long review that reports only at the end loses everything when a turn dies. | More messages: 80 of the Lead's 157 messages tag the Reviewer. |
| Improvement step in every stage, three ways minimum, ninety-minute box, run beside the audit | The starting point scores zero on the job's measure. In an earlier run the team "kept" the stage-2 planner in stages 3 and 4 without trying anything, and our measure fell from 59.3 to 38.7. | Builder time in the box: 61, 47, 80 and 83 minutes in stages 1 to 4. |
| The Builder finds where the loss comes from before it tries anything, and its two best ways are compared on inputs no seat has used | A way tuned on three inputs can lose on the fourth. In stage 1 the comparison on unseen inputs reversed the order of the two best ways. | Minutes of the box: the breakdown and the unseen-input runs took about a quarter of it in stage 1. |
| A clock inside the planner, answer times measured at the largest size before hand-in, at most two send-backs for answer time | One answer over the limit zeroes a whole quarter (run c3). A bar that is too strict costs the stage (runs c4 and c5). | Plans cut by the clock can differ from run to run: 0.05 to 0.34 % of the loss in stage 3 (`RUN_REPORT.md`). |
| No figure from the simulator's code in the product | On 15 December the organizers wrote that the rule is to build to the spec, that the guide does not say whether relying on simulator behaviour counts, and that until they had checked, entries should rely only on what the spec states. We saw no later answer before the deadline, so the mandates keep that line. The seats play the simulator to measure and to see where loss comes from. Its own figures, such as how long after publication an advisory is usually flagged as exploited, stay out of the product; a quantity the spec does not give is worked out by the service from its own records while it runs. | Exposure points on that simulator: public entries that build its exploit timing into the planner report more loss removed than we measure for ours. We did not measure what the line cost us. |
| Fable on the Builder and the Spec Tester, Opus on the Lead and the Reviewer | Same factory family, our own measure: three Sonnet seats plus an Opus Reviewer gave 54.6 and 59.3; four Opus seats gave 63.3 (run c8); Fable on the two seats that write code and tests gave 64.7, and its stage-4 planner held up on a seed outside our usual set (60.5 on four extra quarters, where run c8's scored 46.8). The Builder's mandate also changed between those runs, so this is not a clean comparison. | $301 against $287 for four Opus seats, and 13 h 07 min against 12 h 34 min. |
| Context capped at 200,000 tokens per seat | Uncapped seats grew to 966,000 tokens of context. | Spend for a full run fell from $148 to $100. No cost in quality that we could separate: the first capped run scored lower for another reason, a mandate rule, and every later capped run scored higher than the uncapped one. |
| A program seat for stalls instead of a person | In run c1 the room went silent for 2 h 45 min and one human message ended it. A human message is steering. | A fifth participant with its own mandate and log. It had nothing to do in the submitted run. |
| One small piece per turn, a commit at least every fifteen minutes, every report names its commit | A seat that restarts resumes from the last commit, and a judge can trace any message to a change. | 398 commits for four stages. |

## What we tried that failed

Eleven runs on this track came before the submitted one. "Own measure" is explained under
[The submitted run, measured](#the-submitted-run-measured); higher is better.

| Run | Seats, mandates | Outcome | What broke | What we changed |
|---|---|---|---|---|
| p1, 14 Dec | 3 Sonnet + Opus Reviewer, v16 | 4 stages, own measure 52.0, $148 | The five-hour usage window stopped every seat and they did not wake on reset: one human wake message. Context grew to 966k tokens. | A plan without that window; the context cap. |
| p2, 15 Dec | same, v17 | abandoned | The cap never reached the seats because BAND had not been restarted. | Restart BAND after setting it and confirm from the session logs. |
| p3, 15 Dec | same, v17 | 4 stages, 33.5, $100 | A "two tries at most" rule cut the improvement step short, and one quarter broke a rule on one input kind. Our watch program counted a pause as a stall and interrupted seats that had just woken. | Ideas come from the text and the job's tool compares them on every input kind. The watch counts working time only. |
| c1, 16 Dec | same, v18 | 4 stages, 59.3, 14 h 30 min, $96 | The Lead closed a hand-in without a reply and no seat held the next piece: 2 h 45 min of silence, ended by one human message. One permission prompt on a wildcard delete. | The Lead names the next piece and its seat in every acceptance. The Timekeeper nudges a silent room. A concrete delete rule. |
| c2, 17 Dec | same, v19 | 4 stages, 38.7, 17 h 18 min, $113, no human input | Stages 3 and 4 kept the stage-2 planner; hours went to timing faults found late. | A stage cannot close until three ways are measured. Every planner is measured at the largest size before hand-in. |
| c3, 18 Dec | same, v20 | 4 stages, 54.6, 11 h 14 min, $95, no human input | One stage-4 quarter scored zero on a single late answer. The Reviewer had seen 0.822 s, re-ran alone, got 0.562 s and passed it. | Three or more inputs of every kind, also at the largest size, and the slowest run counts. |
| c4, 18 Dec | 4 Opus, v22 | stopped in stage 3 after 10 h 54 min | Our new 0.6 s bar was too strict and was read as "every version": the team spent hours speeding up the starting version, which is never handed in. | The bar applies to the handed-in version only and went back to four fifths of the limit. |
| c5, 19 Dec | 3 Sonnet + Opus Reviewer, v23 | stopped in stage 3 after about 11 h 25 min | A line left in the Lead's mandate ("go back to the last version that passed") made the Lead hand in the starting version after two timing send-backs, which scores zero. | A late answer is answer time, not a broken rule. Two send-backs at most, then the improved version stays with an open-fault note. The starting version is handed in only when nothing measured better. |
| c7, 19 Dec | 4 Opus, v26 | stopped by us after 35 min | One multi-line shell command raised a permission prompt. It timed out after 300 s and the seat carried on alone, but we had already stopped the screen recording. | Nothing in the factory. Same mandates, new room: run c8. |
| c8, 19 Dec | 4 Opus, v26 | 4 stages, 63.3, 12 h 34 min, $287, no human input | Nothing stopped it. Measured afterwards on a seed outside our usual set, its stage-4 planner scored 46.8 on four quarters, against 61.7 on the usual four. | Fable on the two seats that write code and tests. The Builder first finds where the loss comes from, and its two best ways are compared on inputs no seat has used. |
| c9, 20 Dec | Builder and Spec Tester on Fable, v30 | stopped by us in stage 2 after 4 h; stage 1 own measure 55.8 | Nothing in the run. We stopped it to add two kinds of ways to the Builder's mandate ("count what is likely to come, with the chances the text gives" and "put to use what the starting version leaves unused") after reading how public entries plan. | Mandates v33, new room: the submitted run. |

Run c5 also sat through a 43-minute BAND outage (HTTP 503) and recovered with no human input.

Before the last two runs we read the public repositories of other entries on this track, for
technique only. No code or text from them is in the mandates or the product. What we took is
the two sentences quoted in the c9 row, and each seat still has to find its ways in the stage's
own text: the Builder's notes name the sentence each way rests on.

## How the factory catches and recovers from a bad result

| What goes wrong | What catches it | What happens next |
|---|---|---|
| A sentence read wrongly | The two examples in `RULES.md` differ, or the driver finds a difference between model and service | The Lead rules, quoting the sentence. A product fault goes to the Builder with the seed and the sequence. |
| A rule nobody tested | A planted bug passes every suite | The Reviewer reports it to the Spec Tester, a test is added, the bug is planted again. |
| A build that only works on the Builder's machine | The gate: fresh clone, network off, container built from `RUN.md` | No later review step is sent while the gate fails. |
| A slow answer | Answer times measured at the largest size, one run at a time; over four fifths of the limit goes back | One repair, then a second. After that the improved version stays and the remaining inputs are written down as an open fault. |
| A worse or rule-breaking "improvement" | The Reviewer measures both versions with the job's tool on inputs it picks | Another measured way is handed in; the starting version only if nothing else is left. |
| The same failure a third time | The Lead counts returns | The Lead changes the approach: simplify, rewrite or split. After five send-backs the stage is recorded as blocked and the run moves on, because a passing earlier stage is worth more than a broken later one. |
| A dead or disconnected seat | The Timekeeper, once a minute | Restart; the seat reads its state file and the git history and resumes from the last commit. |
| A silent room | The Timekeeper: folder and every seat quiet for 45 minutes | One fixed nudge to the Lead, and one to every seat 15 minutes later. The texts are in `mandates/timekeeper.md`. |

### In the submitted run

- **Stage 1, a planted bug no test caught.** "No lock around plans" passed the job's tests,
  the team's tests and the driver, and 30 races against the unlocked build showed nothing
  (`ca99f96`, `af3952b`). At full data volume it proved observable; a new team test (`ac66e72`)
  caught it in two of two runs (`664336a`).
- **Stage 1, the improved planner audited.** The Reviewer's audit of the improved planner
  noted that its clock was skipped at pairs that cannot be closed (`3b9a48f`). The Builder made
  the clock read for every scored pair and kept the summary figures between writes (`58cdcf2`,
  `c90b876`, `fc05056`); the recheck passed with a worst answer of 0.506 s at full volume
  (`67bf010`).
- **Stage 2, an improvement that broke tests.** With free upgrades in every plan, seven of the
  team's acceptance tests failed. The Builder limited them to plans with no slot left
  (`6471bcc`), measured that this costs nothing on unseen inputs, and handed that in
  (`4ee3e91`).
- **Stage 3, gate send-back for answer time.** With 50 calls in flight on the largest
  staggered quarter one answer took 0.899 s, over the four-fifths bar (`d57d768`); the Lead
  folded the repair into the improvement step (`848e929`). The Builder's first set-search
  planner took 1.229 s on that day and was dropped in that form; the first repair still
  showed 0.978 s under load (`5e7fbe7`); the handed-in version measured 0.376 s with six runs
  at once (`e5cd156`), and the verdict passed (`91bd7f6`).
- **Stage 4, bugs the job's tests missed.** Of the eight planted bugs the job's tests caught
  three; `470a302` records two of the misses. The team's tests caught all eight.
- **A permission prompt nobody answered.** At 18:54 UTC one compound shell command of the
  Builder (a `docker run` with a shell variable in the container name) raised a permission
  prompt. No one clicked it. It timed out after 300 s and the Builder carried on.

The Timekeeper checked the room once a minute for the whole run and took no action: no
restart, no interrupt, no nudge (`watch/c10-watch.log`).

## The submitted run, measured

| | |
|---|---|
| Delivery time, first to last seat message | 13 h 07 min 15 s |
| Human messages | 1, the dispatch |
| Permission prompts | 1, not answered: it timed out after 300 s and the seat carried on |
| Approvals, reruns | 0 |
| Timekeeper messages | 0 |
| Model spend | $300.54 at list price ($212.08 Fable, $88.46 Opus): 3.97 M output, 427.3 M cache-read, 10.1 M cache-write tokens (`usage.json`). The seats ran on a subscription. |
| Commits | 398 by the seats, ending at `c5921b1`; the commits after it are the team's packaging |
| Planted bugs | 32: the job's tests caught 11, the team's tests 32 |
| Decisions recorded | 263 |
| Seats in a turn at the same time | three or four for 5 h 58 min, two for 4 h 16 min, one for 2 h 54 min (turn events in `room.json`) |

| Stage | Time | Loss against the starting policy on seeds the Builder had not used, measured by the Reviewer (lower is better) | Own measure (higher is better) |
|---|---|---|---|
| 1 | 2 h 09 min | 0.447 | 54.1 |
| 2 | 2 h 36 min | 0.369 | 65.9 |
| 3 | 4 h 38 min | 0.333 | 66.9 |
| 4 | 3 h 47 min | 0.379 | 65.2 |

| Seat | Model | Commits | Room messages | Tool calls |
|---|---|---|---|---|
| Lead | claude-opus-5-5 | 77 | 157 | 536 |
| Reviewer | claude-opus-5-5 | 134 | 113 | 1,268 |
| Spec Tester | claude-fable-5-2 | 100 | 70 | 1,046 |
| Builder | claude-fable-5-2 | 87 | 52 | 1,143 |

**Own measure.** After the run we played each stage folder against the job's simulator with
seeds no seat had used (9101, 9202, 9303, and 9404 for the fourth profile of stage 4). A
quarter's score is the share of the starting policy's loss that the service removed, and stage
N weighs N tenths: 64.7 in total. No rule was broken and the slowest answer was 0.298 s. This
is not the organizers' score: it has no ceiling, no scaling by check pass rate, and the service
ran on the host, not in the capped container. A stage's three or four quarters move by two to
three points with the seed, so we also played stage 3 and stage 4 on a second seed for every
profile; those figures, the script and the raw output are in `measure/`.

**Open at hand-in** (`RUN_REPORT.md`, written by the Lead): no open fault. Two limits are
recorded there:

- The planners of stages 3 and 4 stop improving when a clock runs out, so a plan can differ
  between runs and gets plainer on a slow machine.
- The earlier stages' team tests, run unchanged against stage 4, fail where the stage-4 text
  changes a rule (49 of 177, 13 of 127 and 16 of 127); each kind of failure has a line in
  `DECISIONS.md` quoting the sentence.

## Host configuration and reused work

- **Written before the run, unchanged during it:** the five mandates, the watch program and
  its start script. No product code, test, fixture or design asset was carried into the room.
- **Seat context.** The seats ran with `--claude-context-mode local_config`, so they read the
  machine's Claude Code configuration. There was no global `CLAUDE.md` or `AGENTS.md`. The
  working folder was new, so no memory from earlier runs existed, and no tool call in
  `room.json` opens a memory file.
- **Tools.** The machine had MCP servers configured for other work (Blender, Meshy and two
  claude.ai connectors). The harness loaded them and no seat called them. Every tool call in
  `room.json` is one of Bash, PowerShell, Write, Edit, Read, Grep, ToolSearch, TaskStop or a
  BAND tool (`mcp__jam__*`, `mcp__jam_tasks__*`). The skill tool and web search were switched
  off for the seats with `--claude-disallowed-tool`. Five tool calls read files in the
  harness's own folder for this workspace: a seat's own overflow output and, once, the
  Reviewer's own session log, to recover the commands of a measurement it had run earlier. No
  call opens another run's folder or the team's files.
- **Read-only monitoring.** While the run was going we read it from outside the room: a room
  message dump, a scan for permission and error entries, and token counts from the session
  logs. These scripts post nothing and write nothing into the repository. They are in
  `watch/monitor/`.
- **Added after the run, by the team:** `README.md`, `FACTORY.md`, `LICENSE`, `mandates/`,
  `room.json`, `usage.json`, `watch/` and `measure/`. Nothing else in the repository was
  touched after the last seat commit (`c5921b1`).
- **How the factory was developed.** The mandates, the watch program and this file were
  written over the practice runs above with the help of an AI assistant (Claude) outside the
  room. The seats never saw that work.
