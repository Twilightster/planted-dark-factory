"""Stage 2 "Dashboard": what the service serves at GET /dashboard, checked without a browser.

The behaviour in a browser (open, refresh, error, filter, rows) is checked with a real one at a
desktop and a phone width; these tests hold what can be read from the document itself.
"""
import http.client
import re
import unittest

from helpers import Running

IDS = ["dashboard-token", "dashboard-open", "dashboard-refresh", "dashboard-error", "summary-day",
       "summary-open-exposures", "summary-overdue", "summary-exploited-open", "summary-risk",
       "exposures-ecosystem", "exposures"]


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()
        cls.s.reset()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def get(self, path, token=None, method="GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=5)
        try:
            conn.request(method, path, headers={"Authorization": "Bearer " + token} if token else {})
            r = conn.getresponse()
            return r.status, r.getheader("Content-Type"), r.read().decode("utf-8")
        finally:
            conn.close()

    def test_it_is_a_page_and_needs_no_token(self):
        for token in (None, "tok-ops", "tok-t1", "nobody"):
            status, kind, text = self.get("/dashboard", token)
            self.assertEqual((status, kind), (200, "text/html; charset=utf-8"))
            self.assertTrue(text.startswith("<!doctype html>"))
        self.assertEqual(self.get("/dashboard", method="POST")[0], 405)
        self.assertEqual(self.get("/health")[1], "application/json")

    def test_every_named_element_is_there_once(self):
        text = self.get("/dashboard")[2].split("<script>")[0]                     # the markup, not the script
        for name in IDS:
            self.assertEqual(len(re.findall(r'data-testid="%s"' % re.escape(name), text)), 1, name)
        self.assertRegex(text, r'<input[^>]*data-testid="dashboard-token"[^>]*type="text"')
        self.assertRegex(text, r'<button[^>]*data-testid="dashboard-open"')
        self.assertRegex(text, r'<button[^>]*data-testid="dashboard-refresh"')
        select = re.search(r'<select[^>]*data-testid="exposures-ecosystem".*?</select>', text, re.S).group(0)
        self.assertEqual(re.findall(r'<option value="([^"]*)"', select), ["", "plain", "wren", "heron", "crane"])
        self.assertRegex(text, r'data-testid="dashboard-error"[^>]*hidden')       # hidden until a token is refused
        self.assertRegex(text, r'<section id="fleet"[^>]*hidden')                 # no summary before an open succeeds
        self.assertRegex(text, r'<tbody data-testid="exposures"></tbody>')        # and no rows

    def test_it_loads_nothing_from_anywhere(self):
        text = self.get("/dashboard")[2]
        self.assertEqual(re.findall(r'(?:src|href)\s*=', text), [])               # no file of its own, no other host
        self.assertEqual(re.findall(r'https?://|//[a-z]|url\(|@import', text), [])
        self.assertNotIn("/*CSS*/", text)
        self.assertNotIn("/*JS*/", text)
        self.assertEqual(sorted(set(re.findall(r'read\("(/[a-z]+)', text))), ["/exposures", "/summary"])


if __name__ == "__main__":
    unittest.main()
