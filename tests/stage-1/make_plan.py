"""Write the stage 1 part of TEST_PLAN.md from the rule ids noted on each test.

    python tests/stage-1/make_plan.py          (prints the rules that no test names)

Every test names the RULES.md rows it covers in a comment on its `def` line. Standard
library only; reads RULES.md and the test files, writes TEST_PLAN.md at the top of the repo.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
NOT_AN_ANSWER = {"S1-60": "not an API answer: the loss is measured by the simulator; its parts "
                          "(weights, plans) are covered by S1-59 and S1-03..S1-06"}


def rules():
    found = []
    for line in (REPO / "RULES.md").read_text("utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) > 3 and re.match(r"S1-\d\d", cells[1]):
            rule = re.match(r"S1-\d\d", cells[1]).group(0)
            marks = " ".join(mark for mark in ("HR", "PB") if re.search(rf"\b{mark}\b", cells[1]))
            text = cells[2].replace("`", "")
            found.append((rule, marks, text if len(text) <= 110 else text[:107] + "..."))
    return found


def tests():
    by_rule = {}
    for path in sorted(HERE.glob("test_*.py")):
        group = None
        for line in path.read_text("utf-8").splitlines():
            head = re.match(r"class (\w+)", line)
            if head:
                group = head.group(1)
            test = re.match(r"    def (test_\w+)\(self\):\s*#(.*)", line)
            if test:
                for rule in re.findall(r"S1-\d\d", test.group(2)):
                    by_rule.setdefault(rule, []).append(f"{path.name}::{group}.{test.group(1)}")
                spans = re.findall(r"S1-(\d\d)\.\.S1-(\d\d)", test.group(2))
                for low, high in spans:
                    for number in range(int(low) + 1, int(high)):
                        by_rule.setdefault(f"S1-{number:02d}", []).append(
                            f"{path.name}::{group}.{test.group(1)}")
    return by_rule


def main():
    by_rule, missing, total = tests(), [], 0
    out = ["# TEST_PLAN", "",
           "Which test covers which rule. Written by `tests/stage-1/make_plan.py` from the rule",
           "ids noted on each test; a rule with no test shows as **none**.", "",
           "## Stage 1", "",
           "Run against a running service: `BASE_URL=http://127.0.0.1:<port> python -m unittest "
           "discover -s tests/stage-1`  ",
           "Start the service from source on a free port and run: `python tests/stage-1/local.py`",
           "", "| rule | marks | rule text (start) | tests |", "|---|---|---|---|"]
    for rule, marks, text in rules():
        names = by_rule.get(rule, [])
        total += len(names)
        if names:
            cell = "<br>".join(names)
        elif rule in NOT_AN_ANSWER:
            cell = NOT_AN_ANSWER[rule]
        else:
            cell = "**none**"
            missing.append(rule)
        out.append(f"| {rule} | {marks} | {text} | {cell} |")
    (REPO / "TEST_PLAN.md").write_text("\n".join(out) + "\n", "utf-8", newline="\n")
    print(f"{len(rules())} rules, {total} rule-to-test links, without a test: {missing or 'none'}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
