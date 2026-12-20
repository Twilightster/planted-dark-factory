"""Group 2: releases, advisories, exploited flags, and the texts of §3 (versions, ranges,
package names, ids, days).

RULES.md rows: S1-11, S1-12, S1-14, S1-16, S1-17, S1-18, S1-21, S1-22, S1-23 (advisories),
S1-33..S1-39.
"""
import api
from api import FEED, OPS, Case, advise, advisory_body, flag, get, post, release, scan

A1 = {"advisory_id": "A1", "package": "libz",
      "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
      "severity": 75, "likelihood": 120, "published_day": 3, "exploited_day": None}

GOOD_VERSIONS = ("0.0.0", "0.0.1", "1.0.0", "10.20.30", "1.10.0", "1.9.0",
                 "999999999.999999999.999999999", "123456789.0.0", "0.123456789.0")
BAD_VERSIONS = ("1.2", "1", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "00.0.0", "1.2.00",
                "1000000000.0.0", "0.1000000000.0", "0.0.1000000000", "1.2.3-rc1", "1.2.3+b",
                "v1.2.3", "1.2.x", "1..3", ".1.2", "1.2.", "1.2.3.", " 1.2.3", "1.2.3 ",
                "1.2.3\n", "1. 2.3", "+1.2.3", "-1.2.3", "1.-2.3", "1.2.-3", "1,2,3", "1.2.3a",
                "0x1.2.3", "1e1.2.3", "", "latest", "١.٢.٣", "１.2.3",
                "1.2.³")
NOT_TEXT = (None, 1, 1.2, True, ["1.2.3"], {"major": 1})

GOOD_PACKAGES = ("a", "0", "9z", "lib-z", "a-", "a--b", "0-0", "a" + "b" * 63)
BAD_PACKAGES = ("", "-libz", "Libz", "libZ", "lib_z", "lib.z", "lib z", "lib/z", "lib:z",
                "a" + "b" * 64, "libz\n", "libz ", " libz", "libé", "ａbc")

GOOD_IDS = ("A", "a", "0", "A_1.b:c-D", "-", ".", ":", "_", "CVE-2026-0001", "x" * 64)
BAD_IDS = ("", "A 1", "A/1", "A1\n", " A1", "A1 ", "A+1", "A#1", "A?1", "A%1", "x" * 65,
           "Ä1", "A,1")


class Releases(Case):
    def test_a_release_is_answered_with_201_and_the_release(self):          # S1-33
        got = self.status(release("libz", "1.2.0", 0), 201)
        self.assertEqual(got.json, {"release": {"package": "libz", "version": "1.2.0", "day": 0}})
        got = self.status(release("libq", "0.0.1", 4), 201)
        self.assertEqual(got.json, {"release": {"package": "libq", "version": "0.0.1", "day": 4}})

    def test_an_older_version_can_be_released_later(self):                  # S1-33
        self.status(release("libz", "2.0.0", 0), 201)
        self.status(release("libz", "1.0.0", 1), 201)
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)

    def test_the_same_package_and_version_twice_is_already_released(self):  # S1-34
        self.status(release("libz", "1.2.0", 0), 201)
        self.error(release("libz", "1.2.0", 0), 409, "already_released")
        self.error(release("libz", "1.2.0", 1), 409, "already_released", "another day")
        self.status(release("libz", "1.2.1", 0), 201, "another version")
        self.status(release("libq", "1.2.0", 0), 201, "another package")

    def test_versions_that_are_versions(self):                              # S1-14
        for version in GOOD_VERSIONS:
            with self.subTest(version):
                got = self.status(release("libz", version, 0), 201)
                self.assertEqual(got.json["release"]["version"], version)

    def test_texts_that_are_not_versions(self):                             # S1-14
        for version in BAD_VERSIONS + NOT_TEXT:
            with self.subTest(repr(version)):
                self.error(release("libz", version, 0), 422, "validation_failed", repr(version))

    def test_package_names_that_match(self):                                # S1-17
        for package in GOOD_PACKAGES:
            with self.subTest(package):
                got = self.status(release(package, "1.0.0", 0), 201)
                self.assertEqual(got.json["release"]["package"], package)

    def test_package_names_that_do_not_match(self):                         # S1-17
        for package in BAD_PACKAGES + (None, 5, True, ["libz"]):
            with self.subTest(repr(package)):
                self.error(release(package, "1.0.0", 0), 422, "validation_failed", repr(package))

    def test_day_must_be_an_integer_0_or_more(self):                        # S1-11
        for day in (-1, "3", 1.5, True, None, [0], "", -0.5):
            with self.subTest(repr(day)):
                self.error(release("libz", "1.0.0", day), 422, "validation_failed", repr(day))
        # Lead ruling in DECISIONS.md: a JSON number with a fraction part is not an integer
        raw = b'{"package": "libz", "version": "1.0.0", "day": 3.0}'
        self.error(post("/releases", FEED, raw=raw), 422, "validation_failed", "day 3.0")
        self.error(scan("d1", 0, {"libz": "1.0.0"}), 409, "unknown_release", "nothing released")
        self.status(release("libz", "1.0.0", 0), 201, "day 0")

    def test_malformed_and_incomplete_bodies(self):                         # S1-21
        for name, raw in (("cut short", b'{"package":'), ("empty", b""), ("a list", b"[1]"),
                          ("a string", b'"x"'), ("null", b"null"), ("a number", b"3"),
                          ("not utf-8", b'{"package": "\xff\xfe", "version": "1.0.0", "day": 0}'),
                          ("two documents", b'{"package":"libz","version":"1.0.0","day":0}{}')):
            with self.subTest(name):
                self.error(post("/releases", FEED, raw=raw), 422, "validation_failed", name)
        for name, body in (("no version", {"package": "libz", "day": 0}),
                           ("no package", {"version": "1.0.0", "day": 0}),
                           ("no day", {"package": "libz", "version": "1.0.0"}),
                           ("nothing", {})):
            with self.subTest(name):
                self.error(post("/releases", FEED, body), 422, "validation_failed", name)
        self.error(scan("d1", 0, {"libz": "1.0.0"}), 409, "unknown_release", "nothing released")

    def test_a_field_that_is_not_named_is_refused(self):                    # S1-22
        body = {"package": "libz", "version": "1.0.0", "day": 0, "note": "x"}
        self.error(post("/releases", FEED, body), 422, "validation_failed")
        self.error(scan("d1", 0, {"libz": "1.0.0"}), 409, "unknown_release", "nothing released")

    def test_a_lower_day_is_stale(self):                                    # S1-12
        self.status(release("libz", "1.0.0", 5), 201)
        self.error(release("libz", "1.1.0", 4), 409, "stale_time")
        self.error(scan("d1", 5, {"libz": "1.1.0"}), 409, "unknown_release", "nothing released")
        got = self.status(release("libz", "1.1.0", 5), 201, "the same day is not lower")
        self.assertEqual(got.json, {"release": {"package": "libz", "version": "1.1.0", "day": 5}})


class Advisories(Case):
    def test_an_advisory_is_answered_with_201_and_the_advisory(self):       # S1-35
        got = self.status(advise("A1", 3), 201)        # libz has no release
        self.assertEqual(got.json, {"advisory": A1})

    def test_ops_reads_an_advisory(self):                                   # S1-39
        self.status(advise("A1", 3), 201)
        got = self.status(get("/advisories/A1", OPS), 200)
        self.assertEqual(got.json, {"advisory": A1})
        self.error(get("/advisories/A2", OPS), 404, "not_found")
        self.error(get("/advisories/a1", OPS), 404, "not_found", "ids are case-sensitive")

    def test_ranges_are_kept_as_given(self):                                # S1-35
        ranges = [{"introduced": "2.0.0", "fixed": "2.5.0"}, {"introduced": None, "fixed": "1.0.0"},
                  {"introduced": "3.0.0", "fixed": None}]
        got = self.status(advise("A2", 0, ranges=ranges, severity=0, likelihood=0), 201)
        want = {"advisory_id": "A2", "package": "libz", "ranges": ranges, "severity": 0,
                "likelihood": 0, "published_day": 0, "exploited_day": None}
        self.assertEqual(got.json, {"advisory": want})
        self.assertEqual(self.status(get("/advisories/A2", OPS), 200).json, {"advisory": want})

    def test_a_known_advisory_id_already_exists(self):                      # S1-37
        self.status(advise("A1", 3), 201)
        self.error(advise("A1", 3), 409, "already_exists")
        self.error(advise("A1", 4, package="libq", severity=10), 409, "already_exists")
        self.assertEqual(self.status(get("/advisories/A1", OPS), 200).json, {"advisory": A1})

    def test_number_of_ranges(self):                                        # S1-36
        one = {"introduced": "1.0.0", "fixed": "1.2.0"}
        ten = [{"introduced": f"{i}.0.0", "fixed": f"{i}.5.0"} for i in range(10)]
        self.error(advise("A0", 0, ranges=[]), 422, "validation_failed", "no range")
        self.error(advise("A0", 0, ranges=ten + [one]), 422, "validation_failed", "11 ranges")
        for name, ranges in (("an object", one), ("a string", "1.0.0"), ("null", None)):
            self.error(advise("A0", 0, ranges=ranges), 422, "validation_failed", name)
        self.error(get("/advisories/A0", OPS), 404, "not_found")
        got = self.status(advise("A10", 0, ranges=ten), 201, "10 ranges")
        self.assertEqual(got.json["advisory"]["ranges"], ten)
        self.status(advise("A01", 0, ranges=[one]), 201, "1 range")

    def test_severity_and_likelihood_bounds(self):                          # S1-36
        for name, fields in (("severity -1", {"severity": -1}), ("severity 101", {"severity": 101}),
                             ("severity text", {"severity": "75"}), ("severity 7.5", {"severity": 7.5}),
                             ("severity true", {"severity": True}), ("severity null", {"severity": None}),
                             ("likelihood -1", {"likelihood": -1}),
                             ("likelihood 1001", {"likelihood": 1001}),
                             ("likelihood text", {"likelihood": "1"}),
                             ("likelihood 0.5", {"likelihood": 0.5}),
                             ("likelihood true", {"likelihood": True}),
                             ("likelihood null", {"likelihood": None})):
            with self.subTest(name):
                self.error(advise("A0", 0, **fields), 422, "validation_failed", name)
        self.error(get("/advisories/A0", OPS), 404, "not_found")
        for advisory_id, severity, likelihood in (("L", 0, 0), ("H", 100, 1000)):
            got = self.status(advise(advisory_id, 0, severity=severity, likelihood=likelihood), 201)
            self.assertEqual((got.json["advisory"]["severity"], got.json["advisory"]["likelihood"]),
                             (severity, likelihood))

    def test_missing_and_unknown_fields(self):                              # S1-21, S1-22
        for name in ("advisory_id", "package", "ranges", "severity", "likelihood", "day"):
            with self.subTest(f"no {name}"):
                body = advisory_body("A0", 0)
                del body[name]
                self.error(post("/advisories", FEED, body), 422, "validation_failed", name)
        for name, body in (
                ("extra at the top", advisory_body("A0", 0, note="x")),
                ("published_day given", advisory_body("A0", 0, published_day=0)),
                ("exploited_day given", advisory_body("A0", 0, exploited_day=None)),
                ("extra in a range", advisory_body("A0", 0, ranges=[
                    {"introduced": None, "fixed": "1.0.0", "x": 1}])),
                ("extra in the second range", advisory_body("A0", 0, ranges=[
                    {"introduced": None, "fixed": "1.0.0"},
                    {"introduced": "2.0.0", "fixed": None, "last_affected": "2.1.0"}]))):
            with self.subTest(name):
                self.error(post("/advisories", FEED, body), 422, "validation_failed", name)
        self.error(get("/advisories/A0", OPS), 404, "not_found")

    def test_ranges_that_are_ranges(self):                                  # S1-16
        good = ([{"introduced": None, "fixed": None}], [{"introduced": "1.0.0", "fixed": None}],
                [{"introduced": None, "fixed": "0.0.1"}], [{"introduced": "1.9.0", "fixed": "1.10.0"}],
                [{"introduced": "0.0.0", "fixed": "0.0.1"}],
                [{"introduced": "9.0.0", "fixed": "10.0.0"}],
                [{"introduced": "1.2.9", "fixed": "1.2.10"}])
        for number, ranges in enumerate(good):
            with self.subTest(str(ranges)):
                got = self.status(advise(f"G{number}", 0, ranges=ranges), 201)
                self.assertEqual(got.json["advisory"]["ranges"], ranges)

    def test_ranges_that_are_not_ranges(self):                              # S1-16, S1-14
        bad = [
            ("introduced equals fixed", {"introduced": "1.2.0", "fixed": "1.2.0"}),
            ("introduced newer than fixed", {"introduced": "1.3.0", "fixed": "1.2.0"}),
            ("newer as numbers, older as text", {"introduced": "1.10.0", "fixed": "1.9.0"}),
            ("10.0.0 is newer than 9.0.0", {"introduced": "10.0.0", "fixed": "9.0.0"}),
            ("no fixed", {"introduced": "1.0.0"}),
            ("no introduced", {"fixed": "1.0.0"}),
            ("empty object", {}),
            ("a string", "1.0.0"),
            ("a pair", ["1.0.0", "1.2.0"]),
            ("null", None),
            ("introduced a number", {"introduced": 1, "fixed": "1.2.0"}),
            ("fixed false", {"introduced": "1.0.0", "fixed": False}),
            ("introduced empty", {"introduced": "", "fixed": "1.2.0"}),
        ] + [(f"introduced {text!r}", {"introduced": text, "fixed": None})
             for text in ("1.2", "01.2.3", "1.2.3-rc1", "1000000000.0.0", "1.2.3\n", "*")] \
          + [(f"fixed {text!r}", {"introduced": None, "fixed": text})
             for text in ("1.2", "1.2.03", "v1.2.3", "0.0.1000000000", " 1.2.3", "0")]
        for name, one in bad:
            with self.subTest(name):
                self.error(advise("A0", 0, ranges=[one]), 422, "validation_failed", name)
                good = {"introduced": None, "fixed": "0.5.0"}
                self.error(advise("A0", 0, ranges=[good, one]), 422, "validation_failed",
                           f"{name}, second of two")
        self.error(get("/advisories/A0", OPS), 404, "not_found")

    def test_advisory_ids_and_packages(self):                               # S1-17, S1-18
        for advisory_id in GOOD_IDS:
            with self.subTest(advisory_id):
                got = self.status(advise(advisory_id, 0), 201)
                self.assertEqual(got.json["advisory"]["advisory_id"], advisory_id)
        for advisory_id in BAD_IDS + (None, 7, True):
            with self.subTest(repr(advisory_id)):
                self.error(advise(advisory_id, 0), 422, "validation_failed", repr(advisory_id))
        for package in BAD_PACKAGES + (None, 5):
            with self.subTest(repr(package)):
                self.error(advise("P0", 0, package=package), 422, "validation_failed", repr(package))
        self.error(get("/advisories/P0", OPS), 404, "not_found")
        self.status(advise("P1", 0, package="a" + "b" * 63), 201, "64 characters")

    def test_day_of_an_advisory(self):                                      # S1-11, S1-12
        for day in (-1, "3", 1.5, True, None):
            with self.subTest(repr(day)):
                self.error(advise("A0", day), 422, "validation_failed", repr(day))
        self.status(advise("A1", 3), 201)
        self.error(advise("A2", 2), 409, "stale_time")
        self.error(get("/advisories/A2", OPS), 404, "not_found")
        got = self.status(advise("A2", 3), 201)
        self.assertEqual(got.json["advisory"]["published_day"], 3)


class Exploited(Case):
    def test_a_flag_sets_exploited_day(self):                               # S1-38
        self.status(advise("A1", 3), 201)
        got = self.status(flag("A1", 9), 200)
        self.assertEqual(got.json, {"advisory": {**A1, "exploited_day": 9}})
        self.assertEqual(self.status(get("/advisories/A1", OPS), 200).json,
                         {"advisory": {**A1, "exploited_day": 9}})

    def test_a_flag_on_the_day_of_publication(self):                        # S1-38
        self.status(advise("A1", 3), 201)
        got = self.status(flag("A1", 3), 200)
        self.assertEqual(got.json["advisory"]["exploited_day"], 3)

    def test_a_second_flag_is_already_exploited(self):                      # S1-38
        self.status(advise("A1", 3), 201)
        self.status(flag("A1", 9), 200)
        self.error(flag("A1", 9), 409, "already_exploited")
        self.error(flag("A1", 10), 409, "already_exploited")
        self.assertEqual(self.status(get("/advisories/A1", OPS), 200).json["advisory"]
                         ["exploited_day"], 9)
        # the refusal on day 10 did not raise the highest day: day 9 is still accepted
        self.status(release("libz", "1.0.0", 9), 201)

    def test_an_unknown_advisory_is_404(self):                              # S1-23
        self.error(flag("NOPE", 0), 404, "not_found")
        self.status(advise("A1", 3), 201)
        self.error(flag("A2", 3), 404, "not_found")

    def test_the_body_of_a_flag(self):                                      # S1-21, S1-22, S1-11
        self.status(advise("A1", 3), 201)
        for name, body in (("no day", {}), ("day -1", {"day": -1}), ("day text", {"day": "9"}),
                           ("day 1.5", {"day": 1.5}), ("day null", {"day": None}),
                           ("day true", {"day": True}),
                           ("unknown field", {"day": 9, "exploited": True}),
                           ("advisory_id in the body", {"day": 9, "advisory_id": "A1"})):
            with self.subTest(name):
                self.error(post("/advisories/A1/exploited", FEED, body), 422, "validation_failed",
                           name)
        for name, raw in (("empty", b""), ("a list", b"[9]"), ("a number", b"9"),
                          ("cut short", b'{"day":')):
            with self.subTest(name):
                self.error(post("/advisories/A1/exploited", FEED, raw=raw), 422,
                           "validation_failed", name)
        self.assertIsNone(self.status(get("/advisories/A1", OPS), 200).json["advisory"]
                          ["exploited_day"])

    def test_a_stale_flag_changes_nothing(self):                            # S1-12
        self.status(advise("A1", 3), 201)
        self.status(release("libz", "1.0.0", 8), 201)
        self.error(flag("A1", 7), 409, "stale_time")
        self.assertIsNone(self.status(get("/advisories/A1", OPS), 200).json["advisory"]
                          ["exploited_day"])
        self.status(flag("A1", 8), 200)


if __name__ == "__main__":
    import unittest
    unittest.main()
