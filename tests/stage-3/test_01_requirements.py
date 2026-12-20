"""Stage 3, "Requirements": a release may carry `requires`; up to 10 entries; each another
package of the same ecosystem with a §3 range in the ecosystem's order; not the release's own
package; at most once; the package need not be released; the record always shows `requires`;
anything else is 422 and releases nothing."""
from __future__ import annotations

from api import (Case, FEED, OPS, T1, l1, new_key, post, record, release, req, rng)

SPEC_BODY = {"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 3,
             "requires": [{"package": "libz", "range": {"introduced": "1.2.0", "fixed": "2.0.0"}}]}


def by_name(requires):
    return sorted(requires, key=lambda one: one["package"])


class Record(Case):
    def test_the_release_of_the_text(self):                                   # S3-01
        key = new_key()
        got = self.ok(post("/releases", FEED, SPEC_BODY, key=key), 201, "the release of the text")
        want = {"release": {"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 3,
                            "requires": [{"package": "libz",
                                          "range": {"introduced": "1.2.0", "fixed": "2.0.0"}}]}}
        self.assertEqual(got.json, want)
        again = self.ok(post("/releases", FEED, SPEC_BODY, key=key), 201, "the same key and body")
        self.assertEqual(again.json, want, "a repeat returns the first response")
        self.error(post("/releases", FEED, SPEC_BODY), 409, "already_released",
                   "the same release under a new key")

    def test_a_release_without_requires_shows_an_empty_list(self):            # S3-03
        got = self.ok(post("/releases", FEED, {"package": "libz", "version": "1.0.0", "day": 0}))
        self.assertEqual(got.json, {"release": {"ecosystem": "plain", "package": "libz",
                                                "version": "1.0.0", "day": 0, "requires": []}})
        got = self.ok(release("wren", "libz", "1.0.0"), 201, "wren, no requires")
        self.assertEqual(got.json, record("wren", "libz", "1.0.0"))
        got = self.ok(release("crane", "libz", "1.2-3", 4), 201, "crane, no requires")
        self.assertEqual(got.json, record("crane", "libz", "1.2-3", 4))

    def test_an_empty_requires_is_a_release_that_requires_nothing(self):      # S3-03
        got = self.ok(release("heron", "libz", "2.0", requires=[]), 201, '"requires": []')
        self.assertEqual(got.json, record("heron", "libz", "2.0"))

    def test_several_requirements_are_all_shown(self):                        # S3-01
        requires = [req("libz", "1.2.0", "2.0.0"), req("alpha", None, "3.0.0"),
                    req("mid", "0.1.0", None), req("zeta")]
        got = self.ok(release("wren", "app", "1.0.0", requires=requires), 201, "four requirements")
        release_ = got.json["release"]
        self.assertEqual(by_name(release_["requires"]), by_name(requires))
        self.assertEqual({k: v for k, v in release_.items() if k != "requires"},
                         {"ecosystem": "wren", "package": "app", "version": "1.0.0", "day": 0})

    def test_the_record_keeps_the_order_the_request_gave(self):               # S3-01
        requires = [req("zeta", "1.0.0", None), req("alpha", None, "2.0.0")]
        key = new_key()
        got = self.ok(release("wren", "app", "1.0.0", requires=requires, key=key), 201,
                      "zeta, then alpha")
        self.assertEqual(got.json, record("wren", "app", "1.0.0", requires=requires),
                         "DECISIONS, Lead S3 reading 2: the record repeats the request's order")
        again = self.ok(release("wren", "app", "1.0.0", requires=requires, key=key), 201,
                        "the same call under its key")
        self.assertEqual(again.json, got.json)

    def test_a_requirement_in_plain(self):                                    # S3-01
        got = self.ok(release(None, "app", "1.0.0", requires=[req("libz", "1.0.0", "2.0.0")]),
                      201, "a plain release with a requirement")
        self.assertEqual(got.json, record("plain", "app", "1.0.0",
                                          requires=[req("libz", "1.0.0", "2.0.0")]))

    def test_bounds_are_kept_as_they_were_written(self):                      # S3-05
        requires = [req("libz", "1.0", "2.0.0.0")]
        got = self.ok(release("heron", "app", "1.0", requires=requires), 201,
                      "heron bounds written 1.0 and 2.0.0.0")
        self.assertEqual(got.json, record("heron", "app", "1.0", requires=requires))


class UpToTen(Case):
    @staticmethod
    def many(count):
        return [req(f"p{n:02d}") for n in range(1, count + 1)]

    def test_ten_requirements_are_accepted(self):                             # S3-02
        got = self.ok(release("wren", "app", "1.0.0", requires=self.many(10)), 201, "10 entries")
        self.assertEqual(by_name(got.json["release"]["requires"]), self.many(10))

    def test_eleven_requirements_are_refused_and_nothing_is_released(self):   # S3-02
        self.refused(release("wren", "app", "1.0.1", 7, self.many(11)), "11 entries")
        self.assertEqual(self.summary()["day"], 0, "a refused release does not raise the day")
        self.ok(release("wren", "app", "1.0.1", 0, self.many(10)), 201,
                "the refused release was not released, and day 0 is not stale")

    def test_one_requirement_is_accepted(self):                               # S3-02
        self.ok(release("wren", "app", "1.0.0", requires=self.many(1)), 201, "1 entry")


class Shapes(Case):
    """§4: a wrong type, a missing field, a field not named for the object -> 422."""

    def nothing_released(self):
        self.ok(release("wren", "app", "1.0.0"), 201,
                "none of the refused releases of app 1.0.0 was released")

    def each_refused(self, cases):
        for requires in cases:
            with self.subTest(requires=requires):
                self.refused(release("wren", "app", "1.0.0", requires=requires),
                             f'"requires": {requires!r}')
        self.nothing_released()

    def test_requires_that_is_not_a_list(self):                               # S3-04
        body = {"ecosystem": "wren", "package": "app", "version": "1.0.0", "day": 0}
        for value in (None, {}, "libz", 7, True, {"package": "libz", "range": rng(None, None)}):
            with self.subTest(requires=value):
                self.refused(post("/releases", FEED, dict(body, requires=value)),
                             f'"requires": {value!r}')
        self.nothing_released()

    def test_an_entry_that_is_not_a_requirement(self):                        # S3-04
        self.each_refused([["libz"], [7], [None], [[]], [{}], [True],
                           [req("libz"), "mid"]])

    def test_an_entry_without_package_or_without_range(self):                 # S3-04
        self.each_refused([[{"package": "libz"}], [{"range": rng(None, None)}],
                           [req("libz"), {"package": "mid"}]])

    def test_an_entry_with_a_field_not_named_for_it(self):                    # S3-04
        self.each_refused([[dict(req("libz"), note="x")],
                           [dict(req("libz"), version="1.0.0")],
                           [{"package": "libz", "range": dict(rng(None, None), last="2.0.0")}]])

    def test_a_package_that_is_not_a_name(self):                              # S3-04
        self.each_refused([[req(name)] for name in
                           ("Libz", "", 7, None, "a" * 65, "-libz", "lib z", "lib_z", ["libz"])])

    def test_a_name_of_64_characters_is_a_name(self):                         # S3-04
        self.ok(release("wren", "app", "1.0.0", requires=[req("a" * 64)]), 201,
                "a 64-character package name")

    def test_a_range_that_is_not_a_range(self):                               # S3-04
        self.each_refused([[{"package": "libz", "range": value}] for value in
                           (None, [], "1.0.0", 7, ["1.0.0", "2.0.0"])])

    def test_a_bound_that_is_not_a_version(self):                             # S3-04
        self.each_refused([[req("libz", *pair)] for pair in
                           (("x", None), (None, "x"), (1, None), (None, 2), ("", None),
                            ("1.0", None), (None, "1.0.0.0"), (True, None))])


class Ranges(Case):
    """Ranges are as in §3, in the ecosystem's order."""

    def accepted(self, ecosystem, version, introduced, fixed, why):
        self.ok(release(ecosystem, "app", version, requires=[req("libz", introduced, fixed)]),
                201, why)

    def not_accepted(self, ecosystem, version, introduced, fixed, why):
        self.refused(release(ecosystem, "app", version, requires=[req("libz", introduced, fixed)]),
                     why)
        self.ok(release(ecosystem, "app", version), 201, "the refused release was not released")

    def test_both_bounds_null(self):                                          # S3-05
        self.accepted("wren", "1.0.0", None, None, "[-, -)")

    def test_one_bound_null(self):                                            # S3-05
        self.accepted("wren", "1.0.0", "1.0.0", None, "[1.0.0, -)")
        self.accepted("wren", "1.0.1", None, "1.0.0", "[-, 1.0.0)")

    def test_introduced_is_older_than_fixed_in_plain(self):                   # S3-05
        self.accepted(None, "1.0.0", "1.9.0", "1.10.0", "plain: 1.9.0 is older than 1.10.0")
        self.not_accepted(None, "1.0.1", "1.10.0", "1.9.0", "plain: 1.10.0 is not older")
        self.not_accepted(None, "1.0.2", "1.0.0", "1.0.0", "plain: an empty range")

    def test_heron_order(self):                                               # S3-05
        self.accepted("heron", "1.0", "2.0rc1", "2.0", "heron: 2.0rc1 is older than 2.0")
        self.not_accepted("heron", "1.1", "2.0", "2.0.0", "heron: 2.0 and 2.0.0 are the same")
        self.not_accepted("heron", "1.2", "2.0.post1", "2.0", "heron: 2.0.post1 is newer")
        self.not_accepted("heron", "1.3", "2.0", "2.0rc1", "heron: 2.0 is newer than 2.0rc1")
        self.accepted("heron", "1.4", "99.0", "1!0.3", "heron: the epoch comes first")

    def test_wren_order(self):                                                # S3-05
        self.accepted("wren", "1.0.0", "1.0.0-rc.1", "1.0.0", "wren: a pre-release is older")
        self.not_accepted("wren", "1.0.1", "1.0.0", "1.0.0-rc.1", "wren: the release is newer")
        self.not_accepted("wren", "1.0.2", "1.0.0+a", "1.0.0+b", "wren: build metadata is ignored")

    def test_crane_order(self):                                               # S3-05
        self.accepted("crane", "1.0", "1.0~rc1", "1.0", "crane: ~ is older than the end")
        self.not_accepted("crane", "1.1", "1.0", "1.0~rc1", "crane: 1.0 is newer than 1.0~rc1")
        self.not_accepted("crane", "1.2", "1.2", "1.2-0", "crane: 1.2 and 1.2-0 are the same")

    def test_a_bound_of_another_ecosystem_is_not_a_version(self):             # S3-05
        self.not_accepted("heron", "1.0", "1.4.0-rc.1", None, "wren text in a heron release")
        self.not_accepted(None, "1.0.0", None, "2.0", "heron text in a plain release")
        self.not_accepted("wren", "1.0.0", "2.0", None, "heron text in a wren release")
        self.not_accepted("crane", "1.0", "1!2.0", None, "heron text in a crane release")

    def test_a_bound_longer_than_64_characters(self):                         # S3-05
        self.accepted("wren", "1.0.0", "1.0.0+" + "a" * 58, None, "a bound of 64 characters")
        self.not_accepted("wren", "1.0.1", "1.0.0+" + "a" * 59, None, "a bound of 65 characters")


class OwnAndTwice(Case):
    def test_a_release_cannot_require_its_own_package(self):                  # S3-06
        self.refused(release("wren", "app", "1.0.0", requires=[req("app")]), "app requires app")
        self.refused(release("wren", "app", "1.0.0", requires=[req("libz"), req("app", "2.0.0")]),
                     "app requires libz and app")
        self.refused(release(None, "app", "1.0.0", requires=[req("app")]), "plain app requires app")
        self.ok(release("wren", "app", "1.0.0", requires=[req("libz")]), 201,
                "nothing was released by the refused requests")

    def test_a_package_is_required_at_most_once(self):                        # S3-07
        self.refused(release("wren", "app", "1.0.0",
                             requires=[req("libz", None, "2.0.0"), req("libz", "2.0.0", None)]),
                     "libz twice with different ranges")
        self.refused(release("wren", "app", "1.0.0", requires=[req("libz"), req("libz")]),
                     "libz twice with the same range")
        self.refused(release("wren", "app", "1.0.0",
                             requires=[req("libz"), req("mid"), req("libz", "1.0.0")]),
                     "libz first and third")
        self.ok(release("wren", "app", "1.0.0", requires=[req("libz"), req("libz2")]), 201,
                "libz and libz2 are two packages")


class NotYetReleased(Case):
    def test_the_required_package_need_not_have_a_release(self):              # S3-08
        requires = [req("ghost", "1.0.0", None)]
        got = self.ok(release("wren", "app", "1.0.0", requires=requires), 201,
                      "ghost has no release")
        self.assertEqual(got.json, record("wren", "app", "1.0.0", requires=requires))
        self.runs("d1", 0, ("app", "1.0.0"))
        self.assertEqual(self.deployment("d1")["packages"],
                         [{"ecosystem": "wren", "package": "app", "version": "1.0.0"}])

    def test_two_releases_may_require_each_other(self):                       # S3-08
        self.released(("aa", "1.0.0", [req("bb")]), ("bb", "1.0.0", [req("aa")]))


class Order(Case):
    """§4 check order, §3 days and §12 keys, for a release with `requires`."""

    BAD = [req("libz"), req("libz")]

    def test_the_token_and_the_caller_come_before_the_body(self):             # S3-09
        self.error(release("wren", "app", "1.0.0", requires=self.BAD, token=None), 401,
                   "unauthenticated", "no token, bad requires")
        self.error(release("wren", "app", "1.0.0", requires=self.BAD, token=T1), 403,
                   "forbidden", "a team token, bad requires")
        self.error(release("wren", "app", "1.0.0", requires=self.BAD, token=OPS), 403,
                   "forbidden", "the ops token, bad requires")

    def test_the_body_comes_before_the_state(self):                           # S3-09
        self.released(("app", "1.0.0"))
        self.refused(release("wren", "app", "1.0.0", requires=self.BAD),
                     "bad requires for a release that exists")
        self.error(release("wren", "app", "1.0.0", requires=[req("libz")]), 409,
                   "already_released", "good requires for a release that exists")

    def test_the_body_comes_before_stale_time(self):                          # S3-09
        self.released(("libz", "1.0.0"), day=9)
        self.refused(release("wren", "app", "1.0.0", 5, self.BAD), "bad requires on a stale day")
        self.error(release("wren", "app", "1.0.0", 5, [req("libz")]), 409, "stale_time",
                   "good requires on day 5 after day 9")
        self.ok(release("wren", "app", "1.0.0", 9, [req("libz")]), 201,
                "the stale release was not released")

    def test_a_key_with_other_requires_is_a_reuse(self):                      # S3-09
        key = new_key()
        self.ok(release("wren", "app", "1.0.0", requires=[req("libz")], key=key), 201)
        self.error(release("wren", "app", "1.0.0", requires=[req("mid")], key=key), 409,
                   "idempotency_key_reuse", "the same key, another requirement")
        self.error(release("wren", "app", "1.0.0", key=key), 409,
                   "idempotency_key_reuse", "the same key, no requirement")

    def test_a_refusal_is_repeated_under_its_key(self):                       # S3-09
        key = new_key()
        first = self.refused(release("wren", "app", "1.0.0", requires=self.BAD, key=key))
        again = self.refused(release("wren", "app", "1.0.0", requires=self.BAD, key=key))
        self.assertEqual(again.json, first.json, "the first response again")

    def test_a_second_release_does_not_change_the_requirements(self):         # S3-09
        self.released(("libz", "1.0.0"), ("api", "1.0.0"), ("api", "2.0.0", [req("libz")]))
        self.error(release("wren", "api", "1.0.0", requires=[req("libz")]), 409,
                   "already_released", "api 1.0.0 again, now with a requirement")
        self.error(release("wren", "api", "2.0.0"), 409, "already_released",
                   "api 2.0.0 again, now without")
        self.ok(l1(), 201, "L1")
        self.runs("d1", 0, ("api", "1.0.0"), ("libz", "1.0.0"))
        self.runs("d2", 0, ("api", "2.0.0"), ("libz", "1.0.0"))
        self.assertEqual(self.via("d1", "L1"), ["libz"], "api 1.0.0 requires nothing")
        self.assertEqual(self.via("d2", "L1"), ["api"], "api 2.0.0 requires libz")
