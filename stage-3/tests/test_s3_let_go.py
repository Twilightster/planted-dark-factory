"""A replaced state is let go inside the request that replaces it (reset, import).

Left to the collector, a full quarter's state is freed during some later answer and costs it
several tenths of a second; so nothing may still name the old state once the request is done,
and the collector runs once there.
"""
import gc
import unittest
import weakref
from unittest import mock

import test_s3_group1 as group1
import test_s3_group3 as group3
from test_s2_group2 import OPS

at = group3.at


class LetGo(group1.Posting):
    story = group3.Past.story   # seven days with requirements, an exploited advisory, closed exposures
    get = group3.Past.get

    def used(self):
        """A state that was planned on with both policies' tables and read in the past."""
        self.story()
        self.assertEqual(self.s.post("/plans", {"day": 7, "slots": 5}, token=OPS)[0], 201)
        for day in (2, 5):
            self.assertEqual(self.get(at("/summary", day))[0], 200)
            self.assertEqual(self.get(at("/exposures", day))[0], 200)
        return weakref.ref(self.s.service.state)

    def gone_without_the_collector(self, replace):
        old = self.used()
        self.assertIsNotNone(old())
        gc.collect()
        gc.disable()
        try:
            with mock.patch.object(gc, "collect") as collect:
                replace()
            self.assertIsNone(old(), "something still names the replaced state")
            self.assertEqual(collect.call_count, 1)
        finally:
            gc.enable()

    def test_a_reset_lets_go_of_the_old_state(self):
        self.gone_without_the_collector(lambda: self.assertEqual(self.s.reset()[0], 204))

    def test_an_import_lets_go_of_the_old_state(self):
        status, doc = self.s.call("GET", "/_test/export")
        self.assertEqual(status, 200)
        self.gone_without_the_collector(
            lambda: self.assertEqual(self.s.call("POST", "/_test/import", body=doc)[0], 204))


if __name__ == "__main__":
    unittest.main()
