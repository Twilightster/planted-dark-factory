"""Write the stage 2 part of TEST_PLAN.md from the rule ids noted on each test.

    python tests/stage-2/make_plan.py          (prints the rules that no test names)

Every test names the RULES.md rows it covers in a comment on its `def` line. Standard
library only; reads RULES.md and the test files of this folder and replaces the part of
TEST_PLAN.md from "## Stage 2" on, leaving the stage 1 part as it is. (tests/stage-1/make_plan.py
writes the whole file anew: run this one after it.)
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
HEADING = "## Stage 2"
ELSEWHERE = {"S2-49": "tools/s1_on_later.py: tests/stage-1 unchanged against stage-2, straight and with the "
                      "`ecosystem` field taken out of the answers; the cases are listed in DECISIONS.md"}


def rules():
    found = []
    for line in (REPO / "RULES.md").read_text("utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) > 3 and re.match(r"S2-\d\d", cells[1]):
            rule = re.match(r"S2-\d\d", cells[1]).group(0)
            marks = " ".join(mark for mark in ("HR", "PB") if re.search(rf"\b{mark}\b", cells[1]))
            text = cells[2].replace("`", "")
            found.append((rule, marks, text if len(text) <= 110 else text[:107] + "..."))
    return found


def tests():
    by_rule, count = {}, 0
    for path in sorted(HERE.glob("test_*.py")):
        group = None
        for line in path.read_text("utf-8").splitlines():
            head = re.match(r"class (\w+)", line)
            if head:
                group = head.group(1)
            test = re.match(r"    def (test_\w+)\(self[^)]*\):\s*#(.*)", line)
            if test:
                count += 1
                name = f"{path.name}::{group}.{test.group(1)}"
                for rule in re.findall(r"S2-\d\d", test.group(2)):
                    by_rule.setdefault(rule, []).append(name)
                for low, high in re.findall(r"S2-(\d\d)\.\.S2-(\d\d)", test.group(2)):
                    for number in range(int(low) + 1, int(high)):
                        by_rule.setdefault(f"S2-{number:02d}", []).append(name)
    return by_rule, count


def main():
    (by_rule, count), missing, total = tests(), [], 0
    out = [HEADING, "",
           "Written by `tests/stage-2/make_plan.py` from the rule ids noted on each test; a rule with no",
           "test shows as **none**.", "",
           "Run against a running service: `BASE_URL=http://127.0.0.1:<port> python -m unittest "
           "discover -s tests/stage-2`  ",
           "Start the service from source on a free port and run: `python tests/stage-2/local.py` "
           "(and once more with `PLAN_POLICY=baseline` in the environment)  ",
           "`test_05_dashboard.py` drives Chromium through Playwright (`python -m pip install playwright`, "
           "`python -m playwright install chromium`); everything else is standard library.  ",
           "The stage-1 rules keep their stage-1 tests: `python tools/s1_on_later.py --src stage-2`.",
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
    kept = plan.read_text("utf-8").split("\n" + HEADING, 1)[0].rstrip("\n")
    plan.write_text(kept + "\n\n" + "\n".join(out) + "\n", "utf-8", newline="\n")
    print(f"{len(rules())} rules, {count} tests, {total} rule-to-test links, without a test: {missing or 'none'}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
