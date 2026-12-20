"""Write the stage 3 part of TEST_PLAN.md from the rule ids noted on each test.

    python tests/stage-3/make_plan.py          (prints the rules that no test names)

Every test names the RULES.md rows it covers in a comment on its `def` line. Standard
library only; reads RULES.md and the test files of this folder and replaces the part of
TEST_PLAN.md from "## Stage 3" on, leaving the stage 1 and stage 2 parts as they are.
(tests/stage-2/make_plan.py rewrites everything from "## Stage 2" on: run this one after it.)
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
HEADING = "## Stage 3"
NEWLINE = chr(10)
ELSEWHERE = {"S3-42": "tests/stage-1 and tests/stage-2 run unchanged against stage-3 "
                      "(`python tools/earlier_on_s3.py --tests stage-2`, `python tools/earlier_on_s3.py "
                      "--tests stage-1`); each test that stage 3 makes fail has its S3-42 line in DECISIONS.md"}


def rules():
    found = []
    for line in (REPO / "RULES.md").read_text("utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) > 3 and re.match(r"S3-[0-9][0-9]", cells[1]):
            rule = re.match(r"S3-[0-9][0-9]", cells[1]).group(0)
            marks = " ".join(mark for mark in ("HR", "PB") if mark in re.findall("[A-Z]+", cells[1]))
            text = cells[2].replace("`", "")
            found.append((rule, marks, text if len(text) <= 110 else text[:107] + "..."))
    return found


def tests():
    by_rule, count = {}, 0
    for path in sorted(HERE.glob("test_*.py")):
        group = None
        for line in path.read_text("utf-8").splitlines():
            head = re.match("class ([A-Za-z0-9_]+)", line)
            if head:
                group = head.group(1)
            test = re.match("    def (test_[A-Za-z0-9_]+)[(]self[^)]*[)]: *#(.*)", line)
            if test:
                count += 1
                name = f"{path.name}::{group}.{test.group(1)}"
                for rule in sorted(set(re.findall("S3-[0-9][0-9]", test.group(2)))):
                    by_rule.setdefault(rule, []).append(name)
    return by_rule, count


def main():
    (by_rule, count), missing, total = tests(), [], 0
    out = [HEADING, "",
           "Written by `tests/stage-3/make_plan.py` from the rule ids noted on each test; a rule with no",
           "test shows as **none**.", "",
           "Run against a running service: `BASE_URL=http://127.0.0.1:<port> python -m unittest "
           "discover -s tests/stage-3`  ",
           "Start the service from source on a free port and run: `python tests/stage-3/local.py` "
           "(and once more with `PLAN_POLICY=baseline` in the environment)  ",
           "`test_05_restart_import_parallel.py` starts services of its own from `stage-3`, `stage-2` "
           "and `stage-1` (or SERVICE_SRC, STAGE2_SRC, STAGE1_SRC); everything is standard library.  ",
           "The earlier rules keep their earlier tests: `python tools/earlier_on_s3.py --tests stage-2` "
           "and `python tools/earlier_on_s3.py --tests stage-1`.",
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
