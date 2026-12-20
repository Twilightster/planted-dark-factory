"""Stage 2, "Versions": the text and the order of plain, wren, heron and crane versions, the
64 characters, "the same version", and records keeping the text as written.

Text and order are seen from outside through an advisory's range (stage 1, section 3: "When
both are versions, `introduced` is older than `fixed`", otherwise 422), and again end to end
through releases, scans, exposures and plans."""
from __future__ import annotations

import os

from api import (Case, OPS, advise, fleet_g, get, plan, release, rng, scan, up)

BASELINE = os.environ.get("PLAN_POLICY") == "baseline"

NINE = "999999999"

WREN_OK = ("1.4.0", "1.4.0-rc.2", "1.4.0+exp.7", "1.4.0-rc.2+exp.7", "1.4.0--", "1.4.0-rc-1.x",
           "1.4.0+007", "1.4.0-0", "1.4.0-0a", "1.4.0+1-rc", "1.4.0+-", "0.0.0",
           f"{NINE}.0.0", f"1.4.0-{NINE}")
WREN_BAD = ("1.4", "1.4.0.1", "1.4.0-", "1.4.0+", "1.4.0-rc..2", "1.4.0-rc.", "1.4.0-.rc",
            "1.4.0-rc_1", "1.4.0+a+b", "1.4.0-rc.2+", "1.4.0-01", "1.4.0-rc.01", "1.04.0",
            "01.4.0", "1234567890.0.0", "1.4.0-1234567890", "v1.4.0", "1.4.0 ", " 1.4.0", "",
            "1.4.0-rc 1", "1!1.4.0", "1:1.4.0")
HERON_OK = ("2.0", "1.4.2", "1!0.3", "2.0rc1", "2.0.post3", "3.1.dev0", "7", "0", "1.2.3.4.5",
            "2.0a0", "2.0b12", "0!0", f"{NINE}!1", f"1.0rc{NINE}")
HERON_BAD = ("1.2.3.4.5.6", "2.0rc", "2.0.post", "2.0rc1.post2", "2.0a1b2", "2.0-rc1", "2.0.rc1",
             "2.0post3", "2.0dev1", "2.0RC1", "2.0c1", "2.0.a1", "!2.0", "1!", "1!2!3", "2..0",
             "2.0.", ".2", "2.0+x", "01.2", "2.00", "2.0rc01", "2.0.dev01", "01!2.0",
             "1234567890", "1234567890!1", "2.0a1234567890", "v2.0", "2.0 ", "", "1:2.0",
             "2.0-1")
CRANE_OK = ("1.2", "1.2-3", "2:0.9~rc1-1", "1.10+dfsg.1", "1.2-a", "0", "1.002", "000000001",
            "1.2-~", "1.2-.", "1a", "1..2", "0:0", f"{NINE}:1", "1.2-000000001")
CRANE_BAD = ("a1.2", ".1", "~1", "1.2-", "-1", ":1.2", "1:", "1:a", "1.2_3", "1.2-3-4", "1:2:3",
             "1.1234567890", "1.2-0000000001", "1!1.2", "01:1.2", "1234567890:1", "1 .2", "1.2 ",
             "", "1.2-3_", "1,2")
PLAIN_OK = ("1.2.3", "0.0.0", "1.10.0", f"{NINE}.{NINE}.{NINE}")
PLAIN_BAD = ("1.2", "1.2.3.4", "1.2.3-rc.1", "1.2.3+b", "v1.2.3", "1.2.3 ", " 1.2.3", "1!1.2.3",
             "1:1.2.3", "01.2.3", "1.02.3", "1.2.03", "1234567890.0.0", "1..3", "1.2.", "",
             "1.2.x")

# text -> the ecosystems it is a version of
ACROSS = {
    "1.2.3": ("plain", "wren", "heron", "crane"),
    "2.0": ("heron", "crane"),
    "1.4.0-rc.2": ("wren", "crane"),
    "1.4.0+exp.7": ("wren", "crane"),
    "1.4.0-rc.2+exp.7": ("wren", "crane"),
    "1!0.3": ("heron",),
    "2.0rc1": ("heron", "crane"),
    "2.0.post3": ("heron", "crane"),
    "2:0.9~rc1-1": ("crane",),
    "1.2-3": ("crane",),
    "1.2.3.4": ("heron", "crane"),
}
ALL = ("plain", "wren", "heron", "crane")


class Texts(Case):
    def each(self, ecosystem, good, bad):
        for text in good:
            with self.subTest(ecosystem=ecosystem, version=text):
                self.is_version(ecosystem, text)
        for text in bad:
            with self.subTest(ecosystem=ecosystem, not_a_version=text):
                self.not_version(ecosystem, text)

    def test_plain_text(self):                                                # S2-10, S2-11
        self.each("plain", PLAIN_OK, PLAIN_BAD)
        self.each(None, PLAIN_OK[:1], PLAIN_BAD[:4])

    def test_wren_text(self):                                                 # S2-10, S2-12
        self.each("wren", WREN_OK, WREN_BAD)

    def test_heron_text(self):                                                # S2-10, S2-16
        self.each("heron", HERON_OK, HERON_BAD)

    def test_crane_text(self):                                                # S2-10, S2-19
        self.each("crane", CRANE_OK, CRANE_BAD)

    def test_a_bad_text_is_422_as_fixed_too(self):                            # S2-06
        for ecosystem, bad, good in (("plain", "1.2", "1.2.3"), ("wren", "1.4.0-01", "1.4.0"),
                                     ("heron", "2.0rc", "2.0"), ("crane", "1.2-", "1.2")):
            with self.subTest(ecosystem=ecosystem, fixed=bad):
                self.refused(self.bounds(ecosystem, None, bad))
                self.refused(self.bounds(ecosystem, good, bad))
                self.refused(advise("M1", ecosystem, "vpkg", [rng(None, good), rng(good, bad)]),
                             "a bad bound in the second range")
        self.error(get("/advisories/M1", OPS), 404, "not_found", "M1 was never published")

    def test_a_release_takes_the_text_of_its_ecosystem(self):                 # S2-06
        for text, where in ACROSS.items():
            for ecosystem in ALL:
                with self.subTest(ecosystem=ecosystem, version=text):
                    got = release(ecosystem, "rpkg", text)
                    if (ecosystem, text) == ("wren", "1.4.0-rc.2+exp.7"):
                        self.error(got, 409, "already_released",
                                   "a version, and the same one as 1.4.0-rc.2 released above")
                    elif ecosystem in where:
                        self.ok(got, 201)
                        self.assertEqual(got.json["release"]["version"], text)
                    else:
                        self.refused(got, f"{text!r} is not a {ecosystem} version")

    def test_a_range_takes_the_text_of_its_advisory_s_ecosystem(self):        # S2-06
        for text, where in ACROSS.items():
            for ecosystem in ALL:
                with self.subTest(ecosystem=ecosystem, version=text):
                    if ecosystem in where:
                        self.is_version(ecosystem, text)
                        self.ok(self.bounds(ecosystem, None, text), 201)
                    else:
                        self.not_version(ecosystem, text)
                        self.refused(self.bounds(ecosystem, None, text))

    def test_a_scan_takes_the_text_of_the_entry_s_ecosystem(self):            # S2-06
        for ecosystem in ALL:
            self.ok(release(ecosystem, "spkg", "1.2.3"), 201)
        for text, where in ACROSS.items():
            if text == "1.2.3":
                continue
            for ecosystem in ALL:
                with self.subTest(ecosystem=ecosystem, version=text):
                    got = scan("d1", 0, [(ecosystem, "spkg", text)])
                    if ecosystem in where:
                        self.error(got, 409, "unknown_release",
                                   f"{text!r} is a {ecosystem} version, never released")
                    else:
                        self.refused(got, f"{text!r} is not a {ecosystem} version")
        self.assertEqual(self.deployment("d1")["last_scan_day"], None)
        self.ok(scan("d1", 0, [(eco, "spkg", "1.2.3") for eco in ALL]), 200)

    def test_one_bad_entry_refuses_the_whole_scan(self):                      # S2-06
        self.ok(release("heron", "libz", "2.0"), 201)
        self.ok(release("wren", "app", "1.0.0"), 201)
        self.refused(scan("d1", 0, [("heron", "libz", "2.0"), ("wren", "app", "1.0")]))
        self.assertEqual(self.deployment("d1")["packages"], [])


class SixtyFour(Case):
    WREN_64 = "1.0.0+" + "a" * 58
    WREN_65 = "1.0.0+" + "a" * 59
    CRANE_64 = "1" + "a" * 63
    CRANE_65 = "1" + "a" * 64
    HERON_64 = f"{NINE}!{NINE}.{NINE}.{NINE}.{NINE}.{NINE}rc123"
    HERON_65 = f"{NINE}!{NINE}.{NINE}.{NINE}.{NINE}.{NINE}rc1234"
    HERON_73 = f"{NINE}!{NINE}.{NINE}.{NINE}.{NINE}.{NINE}.post{NINE}"
    CASES = (("wren", WREN_64, WREN_65), ("crane", CRANE_64, CRANE_65),
             ("heron", HERON_64, HERON_65), ("heron", HERON_64, HERON_73))

    def test_the_examples_have_the_lengths_they_claim(self):                  # S2-07
        self.assertEqual([len(t) for t in (self.WREN_64, self.WREN_65, self.CRANE_64,
                                           self.CRANE_65, self.HERON_64, self.HERON_65,
                                           self.HERON_73)], [64, 65, 64, 65, 64, 65, 73])

    def test_a_release_of_64_characters_and_one_of_65(self):                  # S2-07
        for ecosystem, fits, too_long in self.CASES:
            with self.subTest(ecosystem=ecosystem, length=len(too_long)):
                self.refused(release(ecosystem, "lpkg", too_long), f"{len(too_long)} characters")
        for ecosystem, fits in (("wren", self.WREN_64), ("crane", self.CRANE_64),
                                ("heron", self.HERON_64)):
            with self.subTest(ecosystem=ecosystem, length=64):
                got = self.ok(release(ecosystem, "lpkg", fits), 201, "64 characters")
                self.assertEqual(got.json["release"]["version"], fits)

    def test_a_range_bound_of_64_characters_and_one_of_65(self):              # S2-07
        for ecosystem, fits, too_long in self.CASES:
            with self.subTest(ecosystem=ecosystem, length=len(too_long)):
                self.is_version(ecosystem, fits)
                self.ok(self.bounds(ecosystem, None, fits), 201)
                self.not_version(ecosystem, too_long)
                self.refused(self.bounds(ecosystem, None, too_long))

    def test_a_scan_entry_of_64_characters_and_one_of_65(self):               # S2-07
        for ecosystem, fits in (("wren", self.WREN_64), ("crane", self.CRANE_64),
                                ("heron", self.HERON_64)):
            self.ok(release(ecosystem, "lpkg", fits), 201)
        for ecosystem, fits, too_long in self.CASES:
            with self.subTest(ecosystem=ecosystem, length=len(too_long)):
                self.refused(scan("d1", 0, [(ecosystem, "lpkg", too_long)]),
                             f"{len(too_long)} characters: 422, not unknown_release")
        self.assertEqual(self.deployment("d1")["last_scan_day"], None)
        got = self.ok(scan("d1", 0, [("wren", "lpkg", self.WREN_64),
                                     ("crane", "lpkg", self.CRANE_64),
                                     ("heron", "lpkg", self.HERON_64)]), 200)
        self.assertEqual([p["version"] for p in got.json["deployment"]["packages"]],
                         [self.CRANE_64, self.HERON_64, self.WREN_64])

    def test_65_characters_that_are_the_same_version_as_a_short_one(self):    # S2-07
        self.ok(release("wren", "lpkg", "1.0.0"), 201)
        self.refused(scan("d1", 0, [("wren", "lpkg", self.WREN_65)]),
                     "the same version as 1.0.0, but longer than 64 characters")
        self.ok(scan("d1", 0, [("wren", "lpkg", self.WREN_64)]), 200,
                "the same version as 1.0.0, in 64 characters")


class PlainOrder(Case):
    def test_components_compare_as_numbers(self):                             # S2-11
        self.chain("plain", ["0.0.0", "0.0.1", "0.1.0", "0.9.9", "0.10.0", "1.0.0", "1.0.9",
                             "1.0.10", "1.9.0", "1.10.0", "2.0.0", "10.0.0",
                             f"{NINE}.{NINE}.{NINE}"])


class WrenOrder(Case):
    def test_rule_1_the_three_numbers(self):                                  # S2-13
        self.chain("wren", ["1.9.9", "1.10.0-rc.1", "1.10.0", "1.10.1-0", "1.10.1", "2.0.0-a",
                            "10.0.0"])

    def test_rule_2_no_pre_release_is_newer(self):                            # S2-13
        self.older("wren", "1.0.0-rc.1", "1.0.0")
        self.older("wren", "1.0.0-999999999", "1.0.0")
        self.older("wren", "1.0.0-zzzz", "1.0.0+a")
        self.older("wren", "1.0.0", "1.0.1-0")

    def test_rule_3_pre_releases(self):                                       # S2-14
        self.chain("wren", ["1.0.0-Zeta", "1.0.0-alpha", "1.0.0-alpha.beta", "1.0.0-alpha.1",
                            "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1",
                            "1.0.0-1", "1.0.0-2", "1.0.0-10", "1.0.0"])

    def test_rule_3_a_numeric_identifier_is_newer_than_an_alphanumeric_one(self):   # S2-14
        self.older("wren", "1.0.0-alpha.beta", "1.0.0-alpha.1")
        self.older("wren", "1.0.0-rc", "1.0.0-0")
        self.older("wren", "1.0.0-x.zzz", "1.0.0-x.0")
        self.older("wren", "1.0.0-1a", "1.0.0-1")
        self.older("wren", "1.0.0-0a.9", "1.0.0-0.a")

    def test_rule_3_numeric_identifiers_compare_as_numbers(self):             # S2-14
        self.older("wren", "1.0.0-9", "1.0.0-10")
        self.older("wren", "1.0.0-rc.9", "1.0.0-rc.10")
        self.older("wren", "1.0.0-rc.2", "1.0.0-rc.11")

    def test_rule_3_alphanumeric_identifiers_compare_as_strings(self):        # S2-14
        self.older("wren", "1.0.0-rc10", "1.0.0-rc9")
        self.older("wren", "1.0.0-B", "1.0.0-a")
        self.older("wren", "1.0.0--", "1.0.0-a")
        self.older("wren", "1.0.0-a-", "1.0.0-a0")

    def test_rule_3_the_shorter_of_two_equal_starts_is_older(self):           # S2-14
        self.older("wren", "1.0.0-alpha", "1.0.0-alpha.0")
        self.older("wren", "1.0.0-alpha.1", "1.0.0-alpha.1.0")
        self.older("wren", "1.0.0-1", "1.0.0-1.a")
        self.older("wren", "1.0.0-a.b.c", "1.0.0-a.b.c.d")
        self.older("wren", "1.0.0-a.b.c.d", "1.0.0-a.c")

    def test_rule_4_build_metadata_is_ignored(self):                          # S2-15
        self.same("wren", "1.0.0", "1.0.0+b")
        self.same("wren", "1.0.0+a", "1.0.0+b")
        self.same("wren", "1.0.0+1", "1.0.0+2.x")
        self.same("wren", "1.0.0", "1.0.0+1-rc")
        self.same("wren", "1.0.0-rc.1", "1.0.0-rc.1+x.y")
        self.same("wren", "1.0.0-rc.1+a", "1.0.0-rc.1+z")
        self.older("wren", "1.0.0-rc.1+zzz", "1.0.0+aaa")
        self.older("wren", "1.0.0+zzz", "1.0.1+aaa")


class HeronOrder(Case):
    def test_rules_1_and_2_epoch_then_release(self):                          # S2-17
        self.chain("heron", ["1.9", "1.10", "1.10.0.1", "2.0", "2.0.0.0.1", "99.0", "1!0.3",
                             "1!0.3.1", "2!0.1"])

    def test_rule_2_the_shorter_release_is_followed_by_zeros(self):           # S2-17
        self.same("heron", "2.0", "2.0.0")
        self.same("heron", "2.0", "2.0.0.0.0")
        self.same("heron", "2", "2.0.0")
        self.same("heron", "0!2", "2.0")
        self.same("heron", "1!3", "1!3.0.0.0.0")
        self.same("heron", "2.0rc1", "2.0.0rc1")
        self.same("heron", "2.post1", "2.0.0.post1")
        self.older("heron", "2", "2.0.0.0.1")
        self.older("heron", "1.9.9.9.9", "2")

    def test_rule_1_the_epoch_comes_first(self):                              # S2-17
        self.older("heron", "99.9.post9", "1!0.0.dev0")
        self.older("heron", "1!99", "2!0")
        self.older("heron", "9!1", "10!1")

    def test_rules_3_and_4_the_suffix(self):                                  # S2-18
        self.chain("heron", ["2.0.dev9", "2.0a1", "2.0a2", "2.0a10", "2.0b1", "2.0rc1",
                             "2.0rc2", "2.0", "2.0.post1", "2.0.post2", "2.0.1.dev0"])

    def test_rule_3_each_kind_against_each_other(self):                       # S2-18
        self.chain("heron", ["3.1.dev99", "3.1a0", "3.1b0", "3.1rc0", "3.1", "3.1.post0"])

    def test_rule_4_the_suffix_number_is_a_number(self):                      # S2-18
        self.older("heron", "2.0.dev9", "2.0.dev10")
        self.older("heron", "2.0a9", "2.0a10")
        self.older("heron", "2.0b9", "2.0b10")
        self.older("heron", "2.0rc9", "2.0rc10")
        self.older("heron", "2.0.post9", "2.0.post10")
        self.older("heron", "2.0", "2.0.post0")
        self.older("heron", "2.0.dev0", "2.0")

    def test_the_release_comes_before_the_suffix(self):                       # S2-18
        self.older("heron", "1.9.post5", "2.0.dev0")
        self.older("heron", "2.0.post9", "2.0.0.1.dev0")
        self.older("heron", "2.0rc9", "2.0.0.0.1a1")


class CraneOrder(Case):
    def test_epoch_upstream_revision(self):                                   # S2-20
        self.chain("crane", ["1.9", "1.10", "1.10-1", "1.10-2", "1.10-10", "1.10.1", "99.9-9",
                             "1:0.1", "2:0.9~rc1-1"])

    def test_digit_runs_are_numbers_and_a_missing_revision_is_0(self):        # S2-20
        self.same("crane", "1.2", "1.2-0")
        self.same("crane", "1.2", "0:1.2")
        self.same("crane", "1.2", "1.02")
        self.same("crane", "1.2", "1.2-00")
        self.same("crane", "1.2-3", "01.002-003")
        self.same("crane", "1.0a", "1.0a0")
        self.same("crane", "1.2-a", "1.2-a0")
        self.older("crane", "1.2", "1.2-1")
        self.older("crane", "1.2-9", "1.2-10")
        self.older("crane", "1.09", "1.10")
        self.older("crane", "1.2-99", "1.3")
        self.older("crane", "9:1", "10:1")

    def test_the_upstream_part_decides_before_the_revision(self):             # S2-20
        self.older("crane", "1.0-9", "1.0.0")
        self.older("crane", "1.0-9", "1.0a-1")
        self.older("crane", "1.0~rc1-9", "1.0-1")

    def test_the_characters_of_a_run(self):                                   # S2-21
        self.chain("crane", ["1.0~~", "1.0~", "1.0~rc1", "1.0", "1.0A", "1.0a", "1.0ab",
                             "1.0.1", "1.0+1", "1.1"])

    def test_the_characters_of_a_run_in_the_revision(self):                   # S2-21
        self.chain("crane", ["1.2-1~~", "1.2-1~", "1.2-1~1", "1.2-1", "1.2-1Z", "1.2-1a",
                             "1.2-1.", "1.2-1+", "1.2-2"])

    def test_the_end_of_a_run(self):                                          # S2-21
        self.older("crane", "1.0", "1.0.0")
        self.older("crane", "1.1", "1.a")
        self.older("crane", "1.0a", "1.0aa")
        self.older("crane", "1.0~a", "1.0")
        self.older("crane", "1.0a~", "1.0a")
        self.older("crane", "1.0z", "1.0.")
        self.older("crane", "1.0.", "1.0+")
        self.older("crane", "1.0.z", "1.0..")
        self.older("crane", "1.0Z", "1.0a")
        self.older("crane", "1.0aZ", "1.0aa")


class Planned(Case):
    """A plan with slots to spare, one open exposure and one upgrade that closes it."""

    FLEET = staticmethod(fleet_g)

    def plan_closes(self, slots, closing, others):
        """The plan of day 0 with `slots` slots. `closing` is the one upgrade allowed by rule 3
        that closes the open exposure; `others` are all the other upgrades rule 3 allows.
        `slots` is more than every allowed upgrade together can take, so rule 4 puts `closing`
        on the plan under any policy. The starting policy makes no other upgrade ("A starting
        policy" walks the open exposures); another policy may: "Which upgrades go on the plan
        is the service's decision"."""
        got = self.upgrades(plan(0, slots))
        if BASELINE:
            self.assertEqual(got, [closing], "the starting policy: the closing upgrade only")
            return
        self.assertIn(closing, got, f"rule 4: {slots} slots and the open exposure stays open")
        for one in got:
            self.assertIn(one, [closing] + others, "rule 3 does not allow this upgrade")
        pairs = [(one["deployment_id"], one["ecosystem"], one["package"]) for one in got]
        self.assertEqual(len(pairs), len(set(pairs)),
                         "rule 3: at most one upgrade per deployment and package")
        plain = sum(1 for one in got if one["ecosystem"] == "plain")
        shared = {(one["ecosystem"], one["package"], one["version"]) for one in got
                  if one["ecosystem"] != "plain"}
        self.assertLessEqual(plain + len(shared), slots, "rule 3: at most `slots` slots")


class SameVersion(Planned):

    def test_a_release_of_the_same_version_is_already_released(self):         # S2-08
        for ecosystem, first, again in (("heron", "2.0", ("2.0.0", "0!2", "2", "2.0.0.0.0")),
                                        ("wren", "1.0.0+a", ("1.0.0", "1.0.0+b")),
                                        ("crane", "1.2", ("1.2-0", "0:1.2", "1.02", "1.2-00")),
                                        ("plain", "1.2.3", ("1.2.3",))):
            self.ok(release(ecosystem, "libz", first), 201)
            for text in again:
                with self.subTest(ecosystem=ecosystem, released=first, again=text):
                    self.error(release(ecosystem, "libz", text, day=0), 409, "already_released",
                               f"{text!r} is the same version as {first!r}")

    def test_a_scan_may_write_a_released_version_differently(self):           # S2-08, S2-09
        self.ok(release("heron", "libz", "2.0"), 201)
        self.ok(release("wren", "app", "1.0.0"), 201)
        self.ok(release("crane", "tool", "1.2"), 201)
        got = self.ok(scan("d1", 0, [("heron", "libz", "2.0.0"), ("wren", "app", "1.0.0+b7"),
                                     ("crane", "tool", "0:1.02-0")]), 200)
        want = [{"ecosystem": "crane", "package": "tool", "version": "0:1.02-0"},
                {"ecosystem": "heron", "package": "libz", "version": "2.0.0"},
                {"ecosystem": "wren", "package": "app", "version": "1.0.0+b7"}]
        self.assertEqual(got.json["deployment"]["packages"], want)
        self.assertEqual(self.deployment("d1")["packages"], want)
        self.error(scan("d2", 0, [("heron", "libz", "2.0.1")]), 409, "unknown_release")
        self.error(scan("d2", 0, [("wren", "app", "1.0.0-rc.1")]), 409, "unknown_release")
        self.error(scan("d2", 0, [("crane", "tool", "1.2-1")]), 409, "unknown_release")

    def test_a_range_holds_the_same_version_however_written(self):            # S2-08
        for text in ("1.9", "2", "2.1"):
            self.ok(release("heron", "libz", text), 201)
        self.ok(advise("H3", "heron", "libz", [rng("2.0.0", "2.1.0")]), 201)
        self.ok(scan("d1", 0, [("heron", "libz", "1.9.0")]), 200)
        self.ok(scan("d2", 0, [("heron", "libz", "2.0")]), 200)
        self.ok(scan("d3", 0, [("heron", "libz", "0!2.1")]), 200)
        self.assertEqual(self.open_exposures(), [
            {"deployment_id": "d2", "advisory_id": "H3", "ecosystem": "heron", "package": "libz",
             "version": "2.0", "opened_day": 0, "fix_by": 30, "exploited": False,
             "overdue": False}])
        self.plan_closes(3, up("d2", "heron", "libz", "2.1"),
                         [up("d1", "heron", "libz", "2"), up("d1", "heron", "libz", "2.1")])

    def test_a_scan_that_rewrites_the_version_keeps_the_exposure(self):       # S2-08, S2-09
        self.ok(release("heron", "libz", "1.9"), 201)
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201)
        self.ok(scan("d1", 0, [("heron", "libz", "1.9")]), 200)
        self.ok(scan("d1", 2, [("heron", "libz", "1.9.0")]), 200)
        self.assertEqual(self.deployment("d1")["packages"],
                         [{"ecosystem": "heron", "package": "libz", "version": "1.9.0"}])
        self.assertEqual(self.open_exposures(), [
            {"deployment_id": "d1", "advisory_id": "H1", "ecosystem": "heron", "package": "libz",
             "version": "1.9.0", "opened_day": 0, "fix_by": 30, "exploited": False,
             "overdue": False}])

    def test_an_upgrade_to_the_same_version_closes_nothing(self):             # S2-08
        self.ok(release("crane", "tool", "1.2"), 201)
        self.ok(release("crane", "tool", "1.3"), 201)
        self.ok(advise("C1", "crane", "tool", [rng(None, "1.02-1")]), 201)
        self.ok(scan("d1", 0, [("crane", "tool", "1.2-0")]), 200)
        self.assertEqual([r["advisory_id"] for r in self.open_exposures()], ["C1"])
        self.assertEqual(self.upgrades(plan(0, 2)), [up("d1", "crane", "tool", "1.3")])


class AsWritten(Case):
    def test_a_release_as_released_and_ranges_as_published(self):             # S2-09
        got = self.ok(release("heron", "libz", "0!2.0.0"), 201)
        self.assertEqual(got.json["release"]["version"], "0!2.0.0")
        got = self.ok(release("wren", "app", "1.0.0-rc.1+exp.sha.5114f85"), 201)
        self.assertEqual(got.json["release"]["version"], "1.0.0-rc.1+exp.sha.5114f85")
        got = self.ok(release("crane", "tool", "0:01.02-00"), 201)
        self.assertEqual(got.json["release"]["version"], "0:01.02-00")
        ranges = [rng(None, "0:1.02"), rng("1.3-00", "01.4"), rng("2:0.9~rc1-1", None)]
        got = self.ok(advise("C1", "crane", "tool", ranges), 201)
        self.assertEqual(got.json["advisory"]["ranges"], ranges)
        self.assertEqual(self.ok(get("/advisories/C1", OPS), 200).json["advisory"]["ranges"],
                         ranges)
        ranges = [rng("1.0.0-rc.1+one", "1.0.0+two")]
        got = self.ok(advise("W1", "wren", "app", ranges), 201)
        self.assertEqual(got.json["advisory"]["ranges"], ranges)
        ranges = [rng("0!1", "2.0.0.0.0")]
        got = self.ok(advise("H1", "heron", "libz", ranges), 201)
        self.assertEqual(self.ok(get("/advisories/H1", OPS), 200).json["advisory"]["ranges"],
                         ranges)

    def test_an_upgrade_names_the_release_as_it_was_released(self):           # S2-09
        self.ok(release("heron", "libz", "1.9"), 201)
        self.ok(release("heron", "libz", "0!2.0.0"), 201)
        self.ok(advise("H1", "heron", "libz", [rng(None, "2")]), 201)
        self.ok(scan("d1", 0, [("heron", "libz", "1.9.0.0")]), 200)
        self.assertEqual(self.open_exposures()[0]["version"], "1.9.0.0")
        self.assertEqual(self.upgrades(plan(0, 1)), [up("d1", "heron", "libz", "0!2.0.0")])


class EndToEnd(Planned):
    """The order that validates a range is the order that opens exposures and picks upgrades."""

    def run_through(self, ecosystem, versions, introduced, fixed, exposed, target, others):
        """d1, d2, d3 run versions[0..2]; all of `versions` are released. Only `exposed`
        (a deployment id and its version) is in [introduced, fixed); the one upgrade that
        closes it is to `target`. `others` are the other newer releases, (deployment id,
        version): the exposed deployment has none, so the plan is judged on the order too."""
        for text in versions:
            self.ok(release(ecosystem, "libz", text), 201)
        self.ok(advise("E1", ecosystem, "libz", [rng(introduced, fixed)]), 201)
        for deployment_id, text in zip(("d1", "d2", "d3"), versions):
            self.ok(scan(deployment_id, 0, [(ecosystem, "libz", text)]), 200)
        self.assertEqual([(r["deployment_id"], r["version"]) for r in self.open_exposures()],
                         [exposed])
        self.plan_closes(3, up(exposed[0], ecosystem, "libz", target),
                         [up(deployment_id, ecosystem, "libz", text)
                          for deployment_id, text in others])

    def test_plain(self):                                                     # S2-11
        self.run_through("plain", ["1.9.0", "1.10.0", "1.11.0"], "1.10.0", "1.11.0",
                         ("d2", "1.10.0"), "1.11.0", [("d1", "1.10.0"), ("d1", "1.11.0")])

    def test_wren(self):                                                      # S2-14
        self.run_through("wren", ["1.0.0-alpha.beta", "1.0.0-alpha.1", "1.0.0"],
                         "1.0.0-alpha.1", "1.0.0-beta", ("d2", "1.0.0-alpha.1"), "1.0.0",
                         [("d1", "1.0.0-alpha.1"), ("d1", "1.0.0")])

    def test_wren_the_newest_pre_release_is_the_numeric_one(self):            # S2-14
        self.run_through("wren", ["1.0.0-rc.1", "1.0.0-1", "1.0.0-alpha"],
                         "1.0.0-beta", "1.0.0-0", ("d1", "1.0.0-rc.1"), "1.0.0-1",
                         [("d3", "1.0.0-rc.1"), ("d3", "1.0.0-1")])

    def test_heron(self):                                                     # S2-18
        self.run_through("heron", ["2.0.dev1", "2.0", "2.0.post1"], "2.0rc1", "2.0.post1",
                         ("d2", "2.0"), "2.0.post1", [("d1", "2.0"), ("d1", "2.0.post1")])

    def test_heron_a_pre_release_of_the_fixed_version_is_still_affected(self):   # S2-18
        self.run_through("heron", ["2.0rc1", "2.0", "1.9"], "2.0a1", "2.0",
                         ("d1", "2.0rc1"), "2.0", [("d3", "2.0rc1"), ("d3", "2.0")])

    def test_crane(self):                                                     # S2-21
        self.run_through("crane", ["1.0~rc1", "1.0-1", "1.0.1"], "1.0", "1.0.1",
                         ("d2", "1.0-1"), "1.0.1", [("d1", "1.0-1"), ("d1", "1.0.1")])

    def test_crane_a_tilde_revision_is_older(self):                           # S2-21
        self.run_through("crane", ["1.2-1~1", "1.2-1", "1.2"], "1.2-1~", "1.2-1",
                         ("d1", "1.2-1~1"), "1.2-1", [("d3", "1.2-1~1"), ("d3", "1.2-1")])
