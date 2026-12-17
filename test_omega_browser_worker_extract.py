"""3.5.535: the acceptance test for taking omega_browser_worker out of _EMBED_SRC.

The module's own suite drives a real browser and a child process; this file does not. It checks
the three things that prove the extraction is real rather than cosmetic: the module that runs is
a file in the tree, the loader no longer owns the name, and the behaviour that does not need a
browser is unchanged.

The Dockerfile runs this and deletes it in the same RUN, so it never ships.
"""
import os
import time
import unittest

import omega_browser_worker as w


class T(unittest.TestCase):
    def test_module_is_a_file_in_the_tree(self):
        f = getattr(w, "__file__", None)
        self.assertTrue(f, "no __file__: the module is still embedded, not a file")
        self.assertTrue(os.path.isfile(f), f)
        self.assertTrue(os.path.realpath(f).endswith(os.path.join("omega_browser_worker.py")), f)

    def test_the_loader_no_longer_owns_the_name(self):
        from omega import api
        names = [n for n, _b in api._EMBED_SRC]
        self.assertNotIn("omega_browser_worker", names)
        self.assertNotIn("omega_browser_worker", api._EMBED)
        self.assertEqual(os.path.realpath(w.__file__), os.path.realpath(os.path.abspath(w.__file__)))

    def test_signature_round_trip(self):
        key = "k" * 40
        ts = int(time.time())
        body = b'{"a":1}'
        sig = w.sign(key, ts, "n1", body)
        self.assertIsNone(w.verify(key, ts, "n1", sig, body))
        self.assertEqual(w.verify(key, ts, "n1", sig, body), "replay")
        self.assertEqual(w.verify(key, ts, "n2", sig, body), "bad_signature")
        self.assertEqual(w.verify(key, ts, "n3", w.sign(key, ts, "n3", body + b" "), body),
                         "bad_signature")
        self.assertEqual(w.verify(key, ts - 600, "n4", w.sign(key, ts - 600, "n4", body), body),
                         "stale")
        self.assertEqual(w.verify("short", ts, "n5", "x", body), "worker_not_configured")

    def test_spec_validation(self):
        base = {"url": "https://example.com/x", "host": "example.com",
                "username": "u", "password": "p"}
        self.assertIsNone(w._check_spec(dict(base)))
        self.assertEqual(w._check_spec(dict(base, host="evil.com")), "host_mismatch")
        self.assertEqual(w._check_spec(dict(base, username="")), "bad_login")
        self.assertEqual(w._check_spec(dict(base, user_selector="a;b{}")), "bad_selector")
        self.assertEqual(w._check_spec(dict(base, login_url="https://evil.com/x")), "bad_login_url")

    def test_ssrf_refused(self):
        w.TEST_LOOPBACK = False
        try:
            self.assertEqual(w._check_spec({"url": "https://127.0.0.1/x", "host": "127.0.0.1",
                                            "username": "a", "password": "b"}), "private_address")
            self.assertEqual(w._check_spec({"url": "http://example.com/x", "host": "example.com",
                                            "username": "a", "password": "b"}), "bad_url")
        finally:
            w.TEST_LOOPBACK = True


if __name__ == "__main__":
    unittest.main(verbosity=2)
