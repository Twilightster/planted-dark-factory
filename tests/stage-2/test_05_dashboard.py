"""Group 5: the dashboard, in a real browser, at a phone width and a desktop width.

RULES.md rows: S2-34 .. S2-42.

These are the only tests that need more than the standard library: Playwright with its
Chromium (`python -m pip install playwright`, `python -m playwright install chromium`). The
fleet is built over the API; the page is then used the way a person would: type the token,
press the buttons, choose in the select. Elements are found by the `data-testid` names of the
job text only, and what is checked is what a user sees after each action. Every browser
action and every wait has a time limit of seconds.
"""
import re
import time
import unittest
import urllib.parse
import urllib.request

from api import (FEED, OPS, Case, advise, flag, fleet, get, release, reset, rng, s1, scan)

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                   # reported by every test, not hidden
    sync_playwright = None

WIDTHS = {390: 844, 1280: 800}                        # a phone and a desktop: width -> height
WAIT = 5.0                                            # seconds for the page to show a change
SUMMARY = ["day", "open_exposures", "overdue", "exploited_open", "risk"]
PLAYWRIGHT = BROWSER = None


def setUpModule():
    global PLAYWRIGHT, BROWSER
    if sync_playwright is None:
        return
    PLAYWRIGHT = sync_playwright().start()
    BROWSER = PLAYWRIGHT.chromium.launch(headless=True, timeout=30000)


def tearDownModule():
    if BROWSER is not None:
        BROWSER.close()
    if PLAYWRIGHT is not None:
        PLAYWRIGHT.stop()


def tid(name):
    return f'[data-testid="{name}"]'


def both_widths(test):
    """Run the test once per width, each time on a freshly reset fleet F."""
    def run(self):
        for width in WIDTHS:
            with self.subTest(width=width):
                self.status(reset(self.FLEET()), 204)
                test(self, width)
    run.__name__ = test.__name__
    return run


class Dashboard(Case):
    def setUp(self):
        self.assertIsNotNone(BROWSER, "the dashboard tests need Playwright with Chromium: "
                                      "python -m pip install playwright; "
                                      "python -m playwright install chromium")
        super().setUp()

    # ---- the page ---------------------------------------------------------------------------

    def load(self, width):
        """A new browser window of that width on /dashboard."""
        context = BROWSER.new_context(viewport={"width": width, "height": WIDTHS[width]})
        self.addCleanup(context.close)
        context.set_default_timeout(WAIT * 1000)
        context.set_default_navigation_timeout(10000)
        page = context.new_page()
        page.asked = []
        page.on("request", lambda request: page.asked.append(request.url))
        got = page.goto(s1.BASE_URL + "/dashboard", wait_until="load")
        self.assertEqual(got.status, 200, "GET /dashboard in the browser")
        return page

    def attempt(self, read, default=None):
        """A read of the page; a page that is just being replaced gives `default`."""
        try:
            return read()
        except Exception:                             # navigation in progress, element replaced
            return default

    def until(self, page, state, what):
        """Wait up to WAIT seconds for `state()` to hold; fail with what the page shows."""
        deadline = time.monotonic() + WAIT
        while True:
            if self.attempt(state, False):
                return
            if time.monotonic() > deadline:
                self.fail(f"{what}; the page shows: {self.attempt(lambda: self.picture(page))}")
            page.wait_for_timeout(50)

    def seen(self, page, prefix):
        """The data-testids starting with `prefix` of the elements a user can see."""
        found = page.locator(f'[data-testid^="{prefix}"] >> visible=true')
        return found.evaluate_all("all => all.map(one => one.getAttribute('data-testid'))")

    def text(self, page, name):
        return page.locator(tid(name)).inner_text().strip()

    def error_text(self, page):
        """The message of dashboard-error, or None when it is absent or hidden."""
        box = page.locator(tid("dashboard-error"))
        if box.count() == 0 or not box.first.is_visible():
            return None
        return box.first.inner_text().strip()

    def rows(self, page):
        """The data-testids of the children of the `exposures` container, in order."""
        return page.locator(tid("exposures") + " > *").evaluate_all(
            "all => all.map(one => one.getAttribute('data-testid'))")

    def picture(self, page):
        return {"error": self.error_text(page), "summary": self.seen(page, "summary-"),
                "rows": self.rows(page)[:60],
                "visible exposure-*": len(self.seen(page, "exposure-"))}

    def press_open(self, page, token):
        page.locator(tid("dashboard-token")).fill(token)
        page.locator(tid("dashboard-open")).click()

    def choose(self, page, ecosystem):
        page.locator(tid("exposures-ecosystem")).select_option(value=ecosystem)

    # ---- what a user must see ---------------------------------------------------------------

    def fleet_shown(self, page, rows, why=""):
        """The summary of GET /summary and exactly these rows, all visible; no error."""
        want = {"summary-" + field.replace("_", "-"): str(value)
                for field, value in self.summary().items()}
        self.assertEqual(sorted(want), sorted("summary-" + f.replace("_", "-") for f in SUMMARY))
        ids = [f"exposure-{d}/{a}" for d, a in rows]

        def there():
            return (self.rows(page) == ids and self.error_text(page) is None
                    and {name: self.text(page, name) for name in want} == want
                    and set(want) <= set(self.seen(page, "summary-")))
        self.until(page, there, f"{why}: the summary {want} and the rows {ids[:60]} should show")
        for name in ids:
            self.assertTrue(page.locator(tid(name)).is_visible(), f"{why}: row {name} is visible")
        return want

    def nothing_shown(self, page, why):
        self.assertEqual(self.seen(page, "summary-"), [], f"{why}: no summary-* element is visible")
        self.assertEqual(self.seen(page, "exposure-"), [],
                         f"{why}: no exposure-* element is visible")

    def refused(self, page, why):
        """dashboard-error is visible with a message and no part of the fleet is shown."""
        self.until(page, lambda: self.error_text(page) and not self.seen(page, "summary-")
                   and not self.seen(page, "exposure-"),
                   f"{why}: dashboard-error should be visible with a message, and no summary-* "
                   "or exposure-* element")
        page.wait_for_timeout(300)                    # and it stays so
        self.assertTrue(self.error_text(page), f"{why}: dashboard-error with a message")
        self.nothing_shown(page, why)

    def own_host_only(self, page, why):
        own = s1.BASE_URL + "/"
        other = [url for url in page.asked
                 if not url.startswith(own) and urllib.parse.urlsplit(url).scheme in
                 ("http", "https", "ws", "wss", "ftp")]
        self.assertEqual(other, [], f"{why}: the page asked another host")
        self.assertTrue(page.asked, "the browser asked for the page")

    # ---- the fleets -------------------------------------------------------------------------

    def one_heron(self):
        """(d1, H1): heron libz 1.9, opened day 0, severity 75: fix_by 30, weight 3 x 75."""
        for version in ("1.9", "2.0"):
            self.status(release("heron", "libz", version, 0), 201)
        self.status(advise("H1", "heron", "libz", [rng(None, "2.0")], 0), 201)
        self.status(scan("d1", 0, [("heron", "libz", "1.9")]), 200)

    def three(self):
        """(d1, H1) heron, (d1, P1) plain, both fix_by 30; (d2, W1) wren, severity 50, fix_by
        90; nothing in crane."""
        self.one_heron()
        for ecosystem, version in (("plain", "1.0.0"), ("plain", "1.2.0"), ("wren", "1.0.0"),
                                   ("wren", "1.1.0")):
            self.status(release(ecosystem, "libz", version, 0), 201)
        self.status(advise("P1", None, "libz", [rng("1.0.0", "1.2.0")], 0), 201)
        self.status(advise("W1", "wren", "libz", [rng("1.0.0", "1.1.0")], 0, severity=50), 201)
        self.status(scan("d1", 0, [("heron", "libz", "1.9"), (None, "libz", "1.0.0")]), 200)
        self.status(scan("d2", 0, [("wren", "libz", "1.0.0")]), 200)

    # ---- the tests --------------------------------------------------------------------------

    def test_the_page_needs_no_token_and_names_no_other_host(self):         # S2-34
        with urllib.request.urlopen(s1.BASE_URL + "/dashboard", timeout=5) as got:
            self.assertEqual(got.status, 200)
            self.assertIn("text/html", got.headers.get("Content-Type", ""))
            source = got.read().decode("utf-8")
        own = urllib.parse.urlsplit(s1.BASE_URL).netloc
        loading = re.findall(r"<(?:script|link|img|iframe|embed|object|source|video|audio|track)"
                             r"\b[^>]*>", source, re.I)
        named = re.findall(r"(?:src|href|data|poster|srcset)\s*=\s*[\"']?\s*(?:https?:)?//"
                           r"([^/\"'\s>]+)", " ".join(loading), re.I)
        named += re.findall(r"url\(\s*[\"']?\s*(?:https?:)?//([^/\"')\s]+)", source, re.I)
        named += re.findall(r"@import\s+[\"']\s*(?:https?:)?//([^/\"'\s]+)", source, re.I)
        self.assertEqual([host for host in named if host != own], [],
                         "the page source loads from another host")

    def kind(self, page, name):
        return page.locator(tid(name)).evaluate(
            "one => [one.tagName, (one.getAttribute('type') || '').toLowerCase()]")

    def is_button(self, page, name):
        kind = self.kind(page, name)
        self.assertTrue(kind[0] == "BUTTON" or kind in (["INPUT", "button"], ["INPUT", "submit"]),
                        f"{name} is a button, not {kind}")
        self.assertTrue(page.locator(tid(name)).is_visible(), f"{name} is visible")

    @both_widths
    def test_the_controls_are_there_and_nothing_of_the_fleet_before_open(self, width):  # S2-35, S2-38, S2-41
        self.three()
        page = self.load(width)
        kind = self.kind(page, "dashboard-token")
        self.assertEqual(kind[0], "INPUT", "dashboard-token is a text input")
        self.assertIn(kind[1], ("", "text", "password"))
        self.assertTrue(page.locator(tid("dashboard-token")).is_visible())
        self.is_button(page, "dashboard-open")
        self.assertIsNone(self.error_text(page), "no error before any open")
        self.nothing_shown(page, "before any open")
        page.wait_for_timeout(300)
        self.nothing_shown(page, "a moment after the page has loaded")
        self.own_host_only(page, "loading the page")
        self.press_open(page, OPS)
        self.fleet_shown(page, [("d1", "H1"), ("d1", "P1"), ("d2", "W1")], "after open")
        self.is_button(page, "dashboard-refresh")
        self.assertEqual(self.kind(page, "exposures-ecosystem")[0], "SELECT")
        self.assertTrue(page.locator(tid("exposures-ecosystem")).is_visible())
        values = page.locator(tid("exposures-ecosystem") + " option").evaluate_all(
            "all => all.map(one => one.value)")
        self.assertEqual(sorted(values), ["", "crane", "heron", "plain", "wren"],
                         "five options: the empty string and the four ecosystems")
        self.assertEqual(page.locator(tid("exposures")).count(), 1, "one exposures container")
        self.assertTrue(page.locator(tid("dashboard-token")).is_visible())
        self.is_button(page, "dashboard-open")

    @both_widths
    def test_open_with_the_ops_token_shows_the_fleet(self, width):          # S2-35, S2-37, S2-40
        self.one_heron()
        page = self.load(width)
        self.press_open(page, OPS)
        shown = self.fleet_shown(page, [("d1", "H1")], "after open with ops-tok")
        self.assertEqual(shown, {"summary-day": "0", "summary-open-exposures": "1",
                                 "summary-overdue": "0", "summary-exploited-open": "0",
                                 "summary-risk": "225"})
        row = "exposure-d1/H1"
        self.assertEqual({part: self.text(page, f"{row}-{part}")
                          for part in ("package", "version", "due", "state")},
                         {"package": "heron libz", "version": "1.9", "due": "30", "state": "open"})
        for part in ("package", "version", "due", "state"):
            self.assertTrue(page.locator(tid(f"{row}-{part}")).is_visible(), f"{row}-{part}")
        self.assertIsNone(self.error_text(page))
        self.own_host_only(page, "after open")

    @both_widths
    def test_another_token_shows_the_error_and_nothing_of_the_fleet(self, width):   # S2-36, S2-41
        self.one_heron()
        page = self.load(width)
        for token in ("tok-t1", "nope", "", FEED):
            self.press_open(page, token)
            self.refused(page, f"open with the token {token!r}")
        self.press_open(page, OPS)
        self.fleet_shown(page, [("d1", "H1")], "a good open after the refused ones")
        self.press_open(page, "tok-t2")
        self.refused(page, "a team token after a good open: the fleet shown before is gone")
        self.press_open(page, OPS)
        self.fleet_shown(page, [("d1", "H1")], "ops-tok again: the error is gone")
        self.own_host_only(page, "after the opens")

    @both_widths
    def test_choosing_an_ecosystem_shows_its_exposures(self, width):        # S2-38, S2-40
        self.three()
        page = self.load(width)
        self.press_open(page, OPS)
        every = [("d1", "H1"), ("d1", "P1"), ("d2", "W1")]
        shown = self.fleet_shown(page, every, "open, every ecosystem")
        self.assertEqual(shown["summary-open-exposures"], "3")
        self.assertEqual([self.text(page, f"exposure-{d}/{a}-package") for d, a in every],
                         ["heron libz", "plain libz", "wren libz"])
        self.assertEqual([self.text(page, f"exposure-{d}/{a}-version") for d, a in every],
                         ["1.9", "1.0.0", "1.0.0"])
        for ecosystem, rows in (("heron", every[:1]), ("crane", []), ("plain", every[1:2]),
                                ("wren", every[2:]), ("", every), ("plain", every[1:2])):
            self.choose(page, ecosystem)
            shown = self.fleet_shown(page, rows, f"{ecosystem!r} chosen")
            self.assertEqual(shown["summary-open-exposures"], "3",
                             "the summary is the whole fleet's, whatever is chosen")
            seen = self.seen(page, "exposure-")
            want = [f"exposure-{d}/{a}" for d, a in rows]
            for name in want:
                for part in ("", "-package", "-version", "-due", "-state"):
                    self.assertIn(name + part, seen, f"{ecosystem!r} chosen: a user sees it")
            self.assertEqual([name for name in seen
                              if not any(name == one or name.startswith(one + "-") for one in want)],
                             [], f"{ecosystem!r} chosen: no exposure-* element of another row")
        self.own_host_only(page, "after choosing")

    @both_widths
    def test_the_first_50_exposures_of_the_chosen_ecosystem_in_order(self, width):   # S2-39
        body = fleet()
        body["deployments"] = [{"deployment_id": f"p{at:02d}", "team_id": "t1" if at % 2 else "t2",
                                "criticality": 2, "windows": [0]} for at in range(60)]
        self.status(reset(body), 204)
        for ecosystem, version in (("heron", "1.9"), ("heron", "2.0"), ("plain", "1.0.0"),
                                   ("plain", "1.2.0")):
            self.status(release(ecosystem, "libz", version, 0), 201)
        self.status(advise("H1", "heron", "libz", [rng(None, "2.0")], 0), 201)
        self.status(advise("P1", None, "libz", [rng("1.0.0", "1.2.0")], 0), 201)
        for at in range(60):                           # 60 heron exposures, 3 plain ones
            runs = [("heron", "libz", "1.9")] + ([(None, "libz", "1.0.0")] if at < 3 else [])
            self.status(scan(f"p{at:02d}", 0, runs), 200)
        # GET /exposures: p00/H1, p00/P1, p01/H1, p01/P1, p02/H1, p02/P1, then p03/H1 ...
        first = ([(f"p{at:02d}", adv) for at in range(3) for adv in ("H1", "P1")]
                 + [(f"p{at:02d}", "H1") for at in range(3, 47)])
        self.assertEqual(len(first), 50)
        listed = self.status(get("/exposures?limit=50", OPS), 200).json["exposures"]
        self.assertEqual([(e["deployment_id"], e["advisory_id"]) for e in listed], first)
        page = self.load(width)
        self.press_open(page, OPS)
        shown = self.fleet_shown(page, first, "63 open exposures, every ecosystem")
        self.assertEqual(shown["summary-open-exposures"], "63")
        self.choose(page, "plain")
        self.fleet_shown(page, [(f"p{at:02d}", "P1") for at in range(3)], "plain chosen")
        self.choose(page, "heron")
        self.fleet_shown(page, [(f"p{at:02d}", "H1") for at in range(50)],
                         "heron chosen: the first 50 of the 60 heron exposures")
        self.assertEqual(self.text(page, "exposure-p49/H1-package"), "heron libz")
        self.choose(page, "")
        self.fleet_shown(page, first, "every ecosystem again")

    @both_widths
    def test_refresh_reads_again_and_keeps_token_and_filter(self, width):   # S2-42, S2-40, S2-37
        self.three()
        page = self.load(width)
        self.press_open(page, OPS)
        self.fleet_shown(page, [("d1", "H1"), ("d1", "P1"), ("d2", "W1")], "open")
        self.choose(page, "heron")
        self.fleet_shown(page, [("d1", "H1")], "heron chosen")
        # day 31: (d1, H1) and (d1, P1), fix_by 30, are overdue; (d2, W1), fix_by 90, is not;
        # (d3, H1) opens, fix_by 61
        self.status(release("heron", "libq", "1.0", 31), 201)
        self.status(scan("d3", 31, [("heron", "libz", "1.9")]), 200)
        page.wait_for_timeout(300)
        self.assertEqual(self.text(page, "summary-day"), "0", "nothing is read before refresh")
        page.locator(tid("dashboard-refresh")).click()
        shown = self.fleet_shown(page, [("d1", "H1"), ("d3", "H1")], "refresh on day 31")
        # d1 (3): 3x75x5 + 3x75x5 = 2250; d2 (5): 5x50 = 250; d3 (1): 75
        self.assertEqual(shown, {"summary-day": "31", "summary-open-exposures": "4",
                                 "summary-overdue": "2", "summary-exploited-open": "0",
                                 "summary-risk": "2575"})
        self.assertEqual(page.locator(tid("exposures-ecosystem")).input_value(), "heron",
                         "refresh keeps the ecosystem filter")
        self.assertEqual(page.locator(tid("dashboard-token")).input_value(), OPS,
                         "refresh keeps the token")
        self.assertEqual([self.text(page, f"exposure-{d}/H1-state") for d in ("d1", "d3")],
                         ["overdue", "open"])
        self.assertEqual([self.text(page, f"exposure-{d}/H1-due") for d in ("d1", "d3")],
                         ["30", "61"])
        self.status(flag("H1", 31), 200)               # exploited wins over overdue
        page.locator(tid("dashboard-refresh")).click()
        shown = self.fleet_shown(page, [("d1", "H1"), ("d3", "H1")], "refresh after the flag")
        # d1: 3x75x10x5 + 3x75x5 = 12375; d2: 250; d3: 1x75x10 = 750
        self.assertEqual(shown, {"summary-day": "31", "summary-open-exposures": "4",
                                 "summary-overdue": "2", "summary-exploited-open": "2",
                                 "summary-risk": "13375"})
        self.assertEqual([self.text(page, f"exposure-{d}/H1-state") for d in ("d1", "d3")],
                         ["exploited", "exploited"])
        self.choose(page, "")
        self.fleet_shown(page, [("d1", "H1"), ("d1", "P1"), ("d2", "W1"), ("d3", "H1")],
                         "every ecosystem after the refreshes")
        self.assertEqual([self.text(page, f"exposure-{d}/{a}-state")
                          for d, a in (("d1", "P1"), ("d2", "W1"))], ["overdue", "open"])
        self.own_host_only(page, "after open, choose and refresh")


if __name__ == "__main__":
    unittest.main()
