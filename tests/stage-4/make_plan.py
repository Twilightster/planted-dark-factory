"""Write the stage 4 part of TEST_PLAN.md from the rule ids in the names of the tests.

    python tests/stage-4/make_plan.py          (prints the rules that no test names)

A stage-4 test is named `test_s4_NN_...` after the RULES.md row it covers (two rows:
`test_s4_NN_s4_MM_...`). ALSO lists the rows a test checks beside the ones in its name.
Standard library only; reads RULES.md and the test files of this folder and replaces the part
of TEST_PLAN.md from "## Stage 4" on, leaving the parts of stages 1 to 3 as they are.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
HEADING = "## Stage 4"
NEWLINE = chr(10)
ALSO = {
    "test_s4_40_the_stage_4_records_survive_a_hard_kill": ["S4-20", "S4-22", "S4-26", "S4-10",
                                                           "S4-21", "S4-31"],
    "test_s4_40_a_kill_in_the_middle_of_the_timeline": ["S4-20", "S4-22", "S4-26"],
    "test_s4_41_an_import_restores_the_stage_4_records": ["S4-20", "S4-22", "S4-26"],
    "test_s4_42_50_reads_of_what_was_known_and_late_scans_at_once": ["S4-22", "S4-26"],
    "test_s4_42_20_acceptances_with_one_key_at_once": ["S4-31"],
    "test_s4_42_20_acceptances_with_keys_of_their_own_at_once": ["S4-32"],
    "test_s4_42_an_amendment_and_19_withdrawals_at_once": ["S4-10"],
}
ELSEWHERE = {"S4-43": "tests/stage-1, tests/stage-2 and tests/stage-3 run unchanged against "
                      "stage-4 (`python tools/earlier_on_s4.py --tests stage-3`, `--tests stage-2`, "
                      "`--tests stage-1`); each test that stage 4 makes fail has its S4-43 line in "
                      "DECISIONS.md"}


def rules():
    found = []
    for line in (REPO / "RULES.md").read_text("utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) > 3 and re.match(r"S4-[0-9][0-9]", cells[1]):
            rule = re.match(r"S4-[0-9][0-9]", cells[1]).group(0)
            marks = " ".join(mark for mark in ("HR", "PB") if mark in re.findall("[A-Z]+", cells[1]))
            text = cells[2].replace("`", "")
            found.append((rule, marks, text if len(text) <= 110 else text[:107] + "..."))
    return found


def tests():
    by_rule, count, unknown = {}, 0, set(ALSO)
    for path in sorted(HERE.glob("test_*.py")):
        group = None
        for line in path.read_text("utf-8").splitlines():
            head = re.match("class ([A-Za-z0-9_]+)", line)
            if head:
                group = head.group(1)
            test = re.match("    def (test_[A-Za-z0-9_]+)[(]self", line)
            if test:
                count += 1
                name = test.group(1)
                unknown.discard(name)
                named = re.match("test((_s4_[0-9][0-9])+)_", name)
                ids = ["S4-" + two for two in re.findall("_s4_([0-9][0-9])", named.group(1))] \
                    if named else []
                for rule in sorted(set(ids + ALSO.get(name, []))):
                    by_rule.setdefault(rule, []).append(f"{path.name}::{group}.{name}")
    if unknown:
        raise SystemExit(f"ALSO names tests that are not there: {sorted(unknown)}")
    return by_rule, count


def main():
    (by_rule, count), missing, total = tests(), [], 0
    out = [HEADING, "",
           "Written by `tests/stage-4/make_plan.py` from the rule ids in the names of the tests; a rule",
           "with no test shows as **none**.", "",
           "Run against a running service: `BASE_URL=http://127.0.0.1:<port> python -m unittest "
           "discover -s tests/stage-4`  ",
           "Start the service from source on a free port and run: `python tests/stage-4/local.py` "
           "(and once more with `PLAN_POLICY=baseline` in the environment)  ",
           "`test_07_import.py` and `test_08_restart_export_parallel.py` start services of their own "
           "from `stage-4`, `stage-3`, `stage-2` and `stage-1` (or SERVICE_SRC, STAGE3_SRC, STAGE2_SRC, "
           "STAGE1_SRC); everything is standard library.  ",
           "The earlier rules keep their earlier tests: `python tools/earlier_on_s4.py --tests stage-3`, "
           "`--tests stage-2` and `--tests stage-1`.  ",
           "The job text sets no size limit on a request body (stage 1, Resource limits), so there is "
           "no size-limit test.",
           "", "| rule | marks | rule text (start) | tests |", "|---|---|---|---|"]
    for rule, marks, text in rules():
        names = by_rule.get(rule, [])
        total += len(names)
        if names:
            cell = "<br>".join(names)
        elif rule in ELSEWHERE:
            cell = ELSEWHERE[rule]
        else:
            cell = "**none**"
            missing.append(rule)
        out.append(f"| {rule} | {marks} | {text} | {cell} |")
    plan = REPO / "TEST_PLAN.md"
    kept = plan.read_text("utf-8").split(NEWLINE + HEADING, 1)[0].rstrip(NEWLINE)
    plan.write_text(kept + NEWLINE * 2 + NEWLINE.join(out) + NEWLINE, "utf-8", newline=NEWLINE)
    print(f"{len(rules())} rules, {count} tests, {total} rule-to-test links, without a test: {missing or 'none'}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
