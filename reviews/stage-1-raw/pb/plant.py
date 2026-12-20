import sys, pathlib
A = pathlib.Path(r"C:/Users/HP/AppData/Local/Temp/rev-c10-s1-gate-c22343c/stage-1/app")
BUGS = {
 "PB1": [("exposures.py", None, None)],
 "PB2": [("versions.py", '    a, b, c = text.split(".")\n    return (int(a), int(b), int(c))', '    return text  # PB2: compare as text')],
 "PB3": [("versions.py", "(high is None or vkey < high)", "(high is None or vkey <= high)"),
         ("versions.py", 'if rng["fixed"] is not None and not vkey < key(rng["fixed"]):', 'if rng["fixed"] is not None and not vkey <= key(rng["fixed"]):')],
 "PB4": [("service.py", "        except ApiError as e:\n            status, resp = e.status, e.body()\n        idem",
          "        except ApiError as e:\n            status, resp = e.status, e.body()\n            if e.status in (409, 422) and resp['error']['code'] != 'stale_time':\n                state.day = max(state.day, clean['day'])  # PB4\n        idem")],
}
bug = sys.argv[1]
for f, old, new in BUGS[bug]:
    p = A / f; s = p.read_text(encoding="utf-8")
    if old is None:  # PB1
        i = s.index("if severity >= 90:"); j = s.index("return opened_day + 7", i)
        s = s[:j] + "return opened_day + 30  # PB1" + s[j + len("return opened_day + 7"):]
    else:
        assert s.count(old) == 1, (f, old); s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
print("planted", bug)
