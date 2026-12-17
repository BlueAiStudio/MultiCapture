"""Platform-independent tests for the optional features (stitching, OCR text tidy-up, GIF / MP4 writing)."""
import os
import random
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageChops, ImageDraw  # noqa: E402

try:
    import tkinter  # noqa: F401
except ImportError:   # headless Python without Tk: the tested code does not use it
    import types
    for name in ("tkinter", "tkinter.ttk"):
        sys.modules[name] = types.ModuleType(name)
    sys.modules["tkinter"].ttk = sys.modules["tkinter.ttk"]
    for mod in ("PIL.ImageTk",):
        sys.modules[mod] = types.ModuleType(mod)

import extras  # noqa: E402


def page(w=500, h=3000, seed=1):
    """A long 'document': text-like blocks of varying width with blank gaps."""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    y = 10
    while y < h - 20:
        lh = rnd.randint(8, 16)
        x = 10
        while x < w - 60:
            ww = rnd.randint(10, 60)
            d.rectangle((x, y, x + ww, y + lh), fill=(rnd.randint(0, 120),) * 3)
            x += ww + rnd.randint(4, 14)
        y += lh + rnd.randint(4, 20)
    return im


def window(doc, top, view_h, header=0, footer=0):
    """What a scrolled viewport shows: optional fixed header / footer bars."""
    w = doc.width
    out = Image.new("RGB", (w, view_h), "white")
    out.paste(doc.crop((0, top, w, top + view_h - header - footer)), (0, header))
    if header:
        out.paste(Image.new("RGB", (w, header), (30, 60, 200)), (0, 0))
        ImageDraw.Draw(out).text((8, 4), "HEADER", fill="white")
    if footer:
        out.paste(Image.new("RGB", (w, footer), (200, 60, 30)), (0, view_h - footer))
        ImageDraw.Draw(out).text((8, view_h - footer + 4), "FOOTER", fill="white")
    return out


class StitchTest(unittest.TestCase):
    def run_case(self, header, footer, steps):
        doc = page()
        vh = 400
        inner = vh - header - footer
        st = extras.Stitcher(window(doc, 0, vh, header, footer))
        top = 0
        for s in steps:
            top = min(top + s, doc.height - inner)
            r = st.add(window(doc, top, vh, header, footer))
            self.assertIn(r, ("added", "same"))
        res = st.result()
        expect_h = header + top + inner + footer
        self.assertEqual(res.height, expect_h)
        self.assertEqual(res.crop((0, header, doc.width, header + top + inner)).tobytes(),
                         doc.crop((0, 0, doc.width, top + inner)).tobytes())

    def test_plain(self):
        self.run_case(0, 0, [120, 90, 150, 200, 37, 1])

    def test_header_footer(self):
        self.run_case(40, 30, [100, 100, 133, 250, 80])

    def test_end_of_page(self):
        self.run_case(0, 0, [300] * 15)     # last steps hit the bottom and do not move

    def test_inner_panel(self):
        """Only the left panel scrolls; a busy side pane on the right stays still."""
        doc = page(w=400)
        side = page(w=200, h=400, seed=7)
        vh = 400

        def frame(top):
            out = Image.new("RGB", (620, vh), "white")
            out.paste(doc.crop((0, top, 400, top + vh)), (10, 0))
            out.paste(side, (420, 0))
            return out
        st = extras.Stitcher(frame(0))
        top = 0
        for s in [120, 150, 90, 200]:
            top += s
            self.assertEqual(st.add(frame(top)), "added")
        res = st.result()
        self.assertLess(res.width, 420)                 # the still side pane is left out
        self.assertEqual(res.height, top + vh)
        dx = st.x0 - 10                                 # where the result starts inside the panel
        self.assertGreaterEqual(dx, 0)
        w = min(res.width, doc.width - dx)
        self.assertEqual(res.crop((0, 0, w, res.height)).tobytes(), doc.crop((dx, 0, dx + w, top + vh)).tobytes())

    def test_identical(self):
        im = page(h=400)
        self.assertEqual(extras.find_shift(extras.row_sigs(im), extras.row_sigs(im))[0], 0)

    def test_lost(self):
        doc = page()
        st = extras.Stitcher(window(doc, 0, 400))
        self.assertEqual(st.add(window(doc, 1500, 400)), "lost")


def marquee(w, h, phase, seed=3):
    """A logo strip that slides sideways by itself (phase = animation frame)."""
    rnd = random.Random(seed)
    strip = Image.new("RGB", (w * 2, h), (245, 245, 245))
    d = ImageDraw.Draw(strip)
    x = 0
    while x < w * 2:
        ww = rnd.randint(30, 90)
        d.rectangle((x, 10 + rnd.randint(0, 20), x + ww, h - 10 - rnd.randint(0, 20)),
                    fill=(rnd.randint(0, 200), rnd.randint(0, 200), rnd.randint(0, 200)))
        x += ww + rnd.randint(10, 40)
    off = (phase * 37) % w
    return strip.crop((off, 0, off + w, h))


class AnimatedBandTest(unittest.TestCase):
    """A logo strip that keeps sliding near the end of the page must not break the capture."""
    Y = 2860

    def setUp(self):
        self.doc = page()

    def doc_at(self, phase, mw=None, mx=0):
        d = self.doc.copy()
        d.paste(marquee(mw or d.width, 110, phase), (mx, self.Y))
        return d

    def test_scroll_to_bottom(self):
        vh = 400
        st = extras.Stitcher(window(self.doc_at(0), 0, vh))
        top, results = 0, []
        for i in range(1, 15):
            top = min(top + 300, self.doc.height - vh)
            results.append(st.add(window(self.doc_at(i), top, vh)))
        self.assertNotIn("lost", results)
        self.assertEqual(results[-3:], ["same"] * 3)     # at the bottom the page no longer moves
        res = st.result()
        self.assertEqual(res.size, self.doc.size)
        self.assertEqual(res.crop((0, 0, res.width, self.Y)).tobytes(),
                         self.doc.crop((0, 0, res.width, self.Y)).tobytes())

    def test_band_in_the_middle(self):
        """A tall strip in the middle of the page, scrolled past in big steps, then a pause on it."""
        y, h, vh = 1500, 200, 900
        doc = self.doc

        def at(phase):
            d = doc.copy()
            d.paste(marquee(d.width, h, phase), (0, y))
            return d
        st = extras.Stitcher(window(at(0), 0, vh))
        top, results = 0, []
        while top < doc.height - vh:
            top = min(top + 300, doc.height - vh)
            results.append(st.add(window(at(len(results) + 1), top, vh)))
        self.assertEqual(set(results), {"added"})
        res = st.result()
        self.assertEqual(res.size, doc.size)
        self.assertEqual(res.crop((0, 0, res.width, y)).tobytes(), doc.crop((0, 0, res.width, y)).tobytes())
        self.assertEqual(res.crop((0, y + h, res.width, res.height)).tobytes(),
                         doc.crop((0, y + h, res.width, doc.height)).tobytes())
        st = extras.Stitcher(window(at(0), y - 300, vh))       # stopped with the strip in view
        self.assertEqual([st.add(window(at(i), y - 300, vh)) for i in (1, 2, 3)], ["same"] * 3)

    def test_animation_before_scrolling(self):
        """A narrow strip animating before anything scrolls is not taken for an inner panel."""
        vh = 400
        st = extras.Stitcher(window(self.doc_at(0, 300, 100), 2300, vh))
        self.assertEqual([st.add(window(self.doc_at(i, 300, 100), 2300, vh)) for i in (1, 2, 3)], ["same"] * 3)
        top = 2300
        for i in range(4, 7):
            top += 100
            self.assertEqual(st.add(window(self.doc_at(i, 300, 100), top, vh)), "added")
        self.assertEqual(st.w, self.doc.width)
        self.assertEqual(st.result().height, top - 2300 + vh)


class ScrollEndTest(unittest.TestCase):
    """Auto-scroll ends at the end of the page, but not when the window never scrolled at all."""

    def make(self, results):
        sc = extras.ScrollCapture.__new__(extras.ScrollCapture)
        sc.box, sc.auto, sc.gen, sc.closed, sc.same, sc.moved = (0, 0, 100, 100), True, 0, False, 0, False
        sc.notches, sc.sent, sc.lost, sc.prev, sc.unsettled, sc.calm = 1, 1, 0, None, 0, 0
        sc.finished = False
        sc.labels, sc.msgs = [], []
        feed = iter(results)

        class Stitch:
            height = 100

            def add(self, img):
                return next(feed)
        sc.stitch = Stitch()
        sc.bar = type("Bar", (), {"set": lambda _s, m: sc.msgs.append(m)})()
        sc._auto_label = lambda: sc.labels.append(sc.auto)
        sc._loop = lambda: None
        sc.finish = lambda: setattr(sc, "finished", True)
        return sc

    def run_steps(self, sc, n):
        grab, esc = extras.grab_box, extras.esc_pressed
        extras.grab_box, extras.esc_pressed = (lambda box: None), (lambda: False)
        try:
            for _ in range(n):
                if sc.finished:
                    break
                sc._step(sc.gen)
        finally:
            extras.grab_box, extras.esc_pressed = grab, esc

    def test_never_scrolled_switches_to_by_hand(self):
        sc = self.make(["same"] * 3)
        self.run_steps(sc, 3)
        self.assertFalse(sc.finished)
        self.assertFalse(sc.auto)

    def test_end_of_page_finishes(self):
        sc = self.make(["added", "added", "same", "same", "same"])
        self.run_steps(sc, 5)
        self.assertTrue(sc.finished)


class AutoScrollSimTest(unittest.TestCase):
    """Runs ScrollCapture against a simulated window: a clock, a wheel that moves the content by a set
    amount per notch (optionally with a scroll animation), and rows that are painted a moment late."""

    def simulate(self, per_notch, anim=0, lazy=0, view_h=400, noise=False):
        doc = page(h=2600, seed=7)
        if noise:   # picture blocks that the page re-renders slightly differently on every grab
            d = ImageDraw.Draw(doc)
            rnd = random.Random(3)
            for y in range(20, doc.height - 160, 200):
                d.rectangle((12, y, 130, y + 150), fill=(rnd.randint(60, 200), 90, 140))
                for k in range(0, 150, 9):
                    d.line((12, y + k, 130, y + k + 20), fill=(rnd.randint(0, 255),) * 3, width=3)
        grab_n = [0]
        max_top = doc.height - view_h
        clock = {"t": 0, "q": [], "n": 0}
        st = {"p0": 0, "p1": 0, "t0": -10 ** 6, "seen": (0, view_h)}

        class Master:
            def after(self, ms, fn):
                clock["n"] += 1
                clock["q"].append((clock["t"] + ms, clock["n"], fn))

        def pos(t):
            if t >= st["t0"] + anim:
                return st["p1"]
            f = (t - st["t0"]) / anim
            return int(round(st["p0"] + (st["p1"] - st["p0"]) * (1 - (1 - f) ** 2)))

        def wheel(box, n):
            p = pos(clock["t"])
            st.update(p0=p, t0=clock["t"], seen=(p, p + view_h))
            st["p1"] = max(0, min(max_top, int(round(st["p1"] + n * per_notch))))

        def grab(box):
            p = pos(clock["t"])
            img = doc.crop((0, p, doc.width, p + view_h))
            if noise:
                grab_n[0] += 1
                rnd = random.Random(grab_n[0])
                px = img.load()
                for y in range(view_h):
                    if (y + p) % 200 >= 20 and (y + p) % 200 < 170:
                        for x in range(12, 131, 2):
                            v = px[x, y]
                            e = rnd.choice((-6, 0, 6))
                            px[x, y] = tuple(max(0, min(255, c + e)) for c in v)
            if lazy and clock["t"] < st["t0"] + anim + lazy and p + view_h > st["seen"][1]:
                img.paste((255, 255, 255), (0, max(0, st["seen"][1] - p), doc.width, view_h))
            return img

        class Bar:
            def __init__(self, *a, **k):
                self.buttons = {"auto": type("B", (), {"configure": lambda *a, **k: None})()}

            def set(self, m):
                pass

            def destroy(self):
                pass
        saved = {k: getattr(extras, k) for k in ("grab_box", "send_wheel", "cursor_into", "esc_pressed",
                                                  "RegionFrame", "FloatBar")}
        extras.grab_box, extras.send_wheel = grab, wheel
        extras.cursor_into, extras.esc_pressed = (lambda b: None), (lambda: False)
        extras.RegionFrame = lambda *a, **k: type("F", (), {"destroy": lambda self: None})()
        extras.FloatBar = Bar
        out = {}
        try:
            extras.ScrollCapture(Master(), (0, 0, doc.width, view_h), lambda img, err: out.setdefault("img", img))
            while clock["q"] and "img" not in out and clock["t"] < 300000:
                clock["q"].sort()
                clock["t"], _, fn = clock["q"].pop(0)
                fn()
        finally:
            for k, v in saved.items():
                setattr(extras, k, v)
        img = out.get("img")
        self.assertIsNotNone(img)
        self.assertEqual(img.size, doc.size)
        if noise:
            hist = ImageChops.difference(img.convert("L"), doc.convert("L")).histogram()
            self.assertLess(sum(hist[12:]), 50)
        else:
            self.assertEqual(img.tobytes(), doc.tobytes())

    def test_small_steps(self):
        self.simulate(per_notch=60)

    def test_jump_bigger_than_the_view(self):
        # Grids that move a whole screen (or more) per notch: auto-scroll must back up and slow down.
        self.simulate(per_notch=500)

    def test_jump_of_exactly_one_view(self):
        self.simulate(per_notch=400)

    def test_animation_and_late_paint(self):
        # Rows painted after the scroll ends must not end up blank in the result.
        self.simulate(per_notch=90, anim=500, lazy=150)


    def test_rerendered_pictures(self):
        # Thumbnails whose pixels change a little on every grab: no row matches exactly any more.
        self.simulate(per_notch=100, noise=True)

    def test_rerendered_pictures_big_jump(self):
        # ... and the back-up after a jump must land on "same", not "lost".
        self.simulate(per_notch=500, noise=True)


class OcrTextTest(unittest.TestCase):
    def test_cjk_spaces(self):
        self.assertEqual(extras.tidy_ocr_line("截 图 工 具 MultiCapture v1 . 4"), "截图工具 MultiCapture v1 . 4")

    def test_parse(self):
        r = extras.parse_ocr_output("##LANGS:en-US|zh-Hans-CN\n##USED:zh-Hans-CN\n你 好\nHello world\n")
        self.assertEqual(r["langs"], ["en-US", "zh-Hans-CN"])
        self.assertEqual(r["used"], "zh-Hans-CN")
        self.assertEqual(r["text"], "你好\nHello world")

    def test_chunks(self):
        parts = extras.ocr_chunks(page(w=800, h=9000))
        self.assertTrue(all(p.height <= extras.OCR_MAX_SIDE and p.width <= extras.OCR_MAX_SIDE for p in parts))
        self.assertEqual(sum(p.height for p in parts), 9000)


class GifTest(unittest.TestCase):
    def test_save(self):
        import zlib
        rec = extras.Recording((60, 40))
        for i in range(5):
            rec.frames.append(zlib.compress(Image.new("RGB", (60, 40), (i * 40, 0, 0)).tobytes(), 1))
            rec.times.append(i * 0.1)
        rec.end = 0.5
        p = os.path.join(tempfile.mkdtemp(), "t.gif")
        extras.save_gif(rec, p)
        with Image.open(p) as g:
            self.assertEqual(g.n_frames, 5)
            self.assertEqual(g.size, (60, 40))


class AudioWriterTest(unittest.TestCase):
    def _frames(self, path):
        import wave
        with wave.open(path) as w:
            return w.getnframes(), w.readframes(w.getnframes())

    def test_gaps(self):
        p = os.path.join(tempfile.mkdtemp(), "a.wav")
        w = extras.AudioWriter(p, 1000, 1, fill_gaps=True)
        chunk = b"\x01\x00" * 100                 # 0.1 s
        w.add(chunk, 0.3)                          # first chunk arrives late: 0.2 s of silence first
        w.add(chunk, 0.4)
        w.add(chunk, 1.0)                          # 0.5 s with no data (nothing playing)
        w.close(1.5)
        n, data = self._frames(p)
        self.assertEqual(n, 1500)
        self.assertEqual(data[:400], b"\0" * 400)
        self.assertEqual(data[400:800], chunk * 2)
        self.assertEqual(data[800:1800], b"\0" * 1000)

    def test_mic_no_gap_fill(self):
        p = os.path.join(tempfile.mkdtemp(), "m.wav")
        w = extras.AudioWriter(p, 1000, 2, fill_gaps=False)
        chunk = b"\x01\x00\x02\x00" * 100
        w.add(chunk, 0.1)
        w.add(chunk, 0.5)                          # a late chunk is not padded for a microphone
        w.close(0.1)                               # never cut short
        self.assertEqual(self._frames(p)[0], 200)


@unittest.skipUnless(extras.find_ffmpeg(), "ffmpeg not available")
class VideoTest(unittest.TestCase):
    def _take(self, n=30, size=(61, 41), fps=10, audio=0):
        import subprocess
        import wave
        folder = tempfile.mkdtemp()
        video = os.path.join(folder, "video.mp4")
        proc = subprocess.Popen(extras.video_cmd(extras.find_ffmpeg(), size, fps, video), stdin=subprocess.PIPE)
        for i in range(n):
            proc.stdin.write(Image.new("RGB", size, (i * 8, 0, 0)).tobytes())
        proc.stdin.close()
        self.assertEqual(proc.wait(), 0)
        tracks = []
        for k in range(audio):
            p = os.path.join(folder, f"{k}.wav")
            with wave.open(p, "wb") as w:
                w.setnchannels(2 if k else 1)
                w.setsampwidth(2)
                w.setframerate(48000 if k else 44100)
                w.writeframes(b"\x10\x00" * (2 if k else 1) * (44100 * n // fps))
            tracks.append(p)
        return extras.VideoTake(folder, video, tracks, n / fps, [])

    def _probe(self, p):
        import subprocess
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            return None
        return subprocess.run([ffprobe, "-v", "error", "-show_entries", "stream=codec_name", "-of", "csv=p=0", p],
                              capture_output=True, text=True).stdout.split()

    def _check(self, audio):
        take = self._take(audio=audio)
        out = os.path.join(tempfile.mkdtemp(), "out.mp4")
        extras.save_video(take, out)
        self.assertFalse(os.path.exists(take.folder))           # temporary files removed
        with open(out, "rb") as f:
            self.assertEqual(f.read(8)[4:], b"ftyp")
        codecs = self._probe(out)
        if codecs is not None:
            self.assertEqual(codecs, ["h264"] + (["aac"] if audio else []))

    def test_silent(self):
        self._check(0)

    def test_one_track(self):
        self._check(1)

    def test_two_tracks_mixed(self):
        self._check(2)


if __name__ == "__main__":
    unittest.main()
