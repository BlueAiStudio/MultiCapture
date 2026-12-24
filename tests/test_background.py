"""Tests for the background workers, the thumbnail files, the freeze log and the lazy board picture."""
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

import background  # noqa: E402


def wait_for(cond, limit=10):
    end = time.time() + limit
    while not cond() and time.time() < end:
        time.sleep(0.02)
    return cond()


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="mc_bg_")

    def test_thumb_only_with_the_same_key(self):
        p = os.path.join(self.dir, "a.thumb.png")
        im = Image.new("RGB", (30, 20), (1, 2, 3))
        background.write_thumb(im, p, "k1")
        self.assertEqual(background.read_thumb(p, "k1").getpixel((0, 0)), (1, 2, 3))
        self.assertIsNone(background.read_thumb(p, "k2"))
        self.assertIsNone(background.read_thumb(p + "x", "k1"))

    def test_unwanted_write_leaves_the_old_file(self):
        p = os.path.join(self.dir, "a.png")
        background.write_png(Image.new("RGB", (4, 4), "red"), p)
        self.assertFalse(background.write_png(Image.new("RGB", (4, 4), "blue"), p, wanted=lambda: False))
        self.assertEqual(background.read_image(p).getpixel((0, 0)), (255, 0, 0))
        self.assertEqual(os.listdir(self.dir), ["a.png"])


class Loading(unittest.TestCase):
    def test_new_cells_replace_waiting_ones_and_go_first(self):
        got, gate, started = [], threading.Event(), threading.Event()
        ld = background.Loader(got.append)

        def slow():
            started.set()
            gate.wait(5)
            return "slow"
        ld.set_cells({"slow": slow})
        self.assertTrue(started.wait(5))
        ld.add_thumb("t", lambda: "thumb")
        ld.set_cells({"old": lambda: "old"})
        ld.set_cells({"slow": lambda: "again", "new": lambda: "new"})     # "slow" is being made already
        gate.set()
        self.assertTrue(wait_for(lambda: len(got) == 3))
        time.sleep(0.1)
        self.assertEqual(got, ["slow", "new", "thumb"])

    def test_an_error_does_not_stop_it(self):
        got = []
        ld = background.Loader(got.append)
        ld.add_thumb(1, lambda: 1 / 0)
        ld.add_thumb(2, lambda: "ok")
        self.assertTrue(wait_for(lambda: got == ["ok"]))


class Freeze(unittest.TestCase):
    def test_log_names_the_running_function(self):
        path = os.path.join(tempfile.mkdtemp(prefix="mc_bg_"), "freezes.log")
        old, background.HangWatch.AFTER = background.HangWatch.AFTER, 0.5
        real, background.HangWatch._hung = background.HangWatch._hung, lambda self: True
        try:
            w = background.HangWatch(path, version="9.9")
            w.beat("view All")

            def slow_function_under_test():
                time.sleep(2)
            slow_function_under_test()
            w.beat()
            self.assertTrue(wait_for(lambda: "answered again" in open(path, encoding="utf-8").read()))
            w.close()
        finally:
            background.HangWatch.AFTER, background.HangWatch._hung = old, real
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("v9.9  not responding  (view All)", text)
        self.assertIn("slow_function_under_test", text)

    def test_no_entry_while_windows_says_it_is_fine(self):
        path = os.path.join(tempfile.mkdtemp(prefix="mc_bg_"), "freezes.log")
        old, background.HangWatch.AFTER = background.HangWatch.AFTER, 0.2
        real, background.HangWatch._hung = background.HangWatch._hung, lambda self: False
        try:
            w = background.HangWatch(path)
            time.sleep(1.2)
            w.close()
        finally:
            background.HangWatch.AFTER, background.HangWatch._hung = old, real
        self.assertFalse(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
