"""The four ecosystems' version texts and orders (stage 2, "Versions").

Each parser takes a text and returns its key, or None when the text is not a version of that
ecosystem. Keys of one ecosystem compare as the text says its versions do, and two versions
are the same version exactly when their keys are equal.
"""
import re

NUM = r"(?:0|[1-9][0-9]{0,8})"   # a number: decimal, at most 9 digits, no leading zero

_PLAIN = re.compile(r"(%s)\.(%s)\.(%s)" % (NUM, NUM, NUM))
_WREN = re.compile(r"(%s)\.(%s)\.(%s)(?:-([0-9A-Za-z.-]+))?(?:\+([0-9A-Za-z.-]+))?" % (NUM, NUM, NUM))
_HERON = re.compile(r"(?:(%s)!)?(%s(?:\.%s){0,4})(?:(a|b|rc)(%s)|\.(post|dev)(%s))?" % (NUM, NUM, NUM, NUM, NUM))
_CRANE = re.compile(r"(?:(%s):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?" % NUM)
_NUMBER = re.compile(NUM)
_RUNS = re.compile(r"([^0-9]*)([0-9]*)")
_TOO_LONG_RUN = re.compile(r"[0-9]{10}")
_HERON_RANK = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}
_END = (1,)   # crane: the end of a run of non-digits; also what a part is followed by


def plain(text):
    m = _PLAIN.fullmatch(text)
    return None if m is None else tuple(int(part) for part in m.groups())


def _wren_identifier(text):
    """A pre-release identifier's key: numeric ones are newer than alphanumeric ones."""
    if text.isdigit():
        return (1, int(text), "") if _NUMBER.fullmatch(text) else None
    return (0, 0, text)


def wren(text):
    m = _WREN.fullmatch(text)
    if m is None:
        return None
    core = tuple(int(part) for part in m.group(1, 2, 3))
    pre, build = m.group(4), m.group(5)
    if build is not None and "" in build.split("."):
        return None
    if pre is None:
        return core + (1, ())          # no pre-release: newer than any with one
    keys = []
    for identifier in pre.split("."):
        key = _wren_identifier(identifier) if identifier else None
        if key is None:
            return None
        keys.append(key)
    return core + (0, tuple(keys))     # a shorter pre-release that starts the longer one is older


def heron(text):
    m = _HERON.fullmatch(text)
    if m is None:
        return None
    release = [int(part) for part in m.group(2).split(".")]
    release += [0] * (5 - len(release))
    kind = m.group(3) or m.group(5)
    number = m.group(4) or m.group(6) or "0"
    return (int(m.group(1) or "0"), tuple(release), _HERON_RANK[kind], int(number))


def _crane_rank(char):
    if char == "~":
        return 0
    if char == ".":
        return 300
    if char == "+":
        return 301
    return 2 + ord(char)               # a letter: after the end of a run, before "." and "+"


def _crane_part(text):
    """Alternating runs: non-digits (ranked, then the end mark), digits (as a number), and so on.

    A part that stops is followed by empty runs. The closing _END stands for the next empty run
    of non-digits; the other part has a non-empty run there, so the two always differ at it.
    """
    key = []
    for letters, digits in _RUNS.findall(text):
        if not letters and not digits:
            continue
        key.append(tuple(_crane_rank(char) for char in letters) + _END)
        key.append(int(digits) if digits else 0)
    key.append(_END)
    return tuple(key)


def crane(text):
    m = _CRANE.fullmatch(text)
    if m is None or _TOO_LONG_RUN.search(text[text.find(":") + 1:]):
        return None
    return (int(m.group(1) or "0"), _crane_part(m.group(2)), _crane_part(m.group(3) or "0"))


PARSE = {"plain": plain, "wren": wren, "heron": heron, "crane": crane}
