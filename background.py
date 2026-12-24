# -*- coding: utf-8 -*-
"""Work that must not hold up the window: reading session pictures, thumbnails and board cells in a
worker thread, and a small log of the moments when the window froze anyway.

Nothing here touches Tk: results are handed to `post`, which puts them on the app's queue."""
import io
import os
import queue
import sys
import threading
import time
import traceback
from datetime import datetime

from PIL import Image, PngImagePlugin

# Windows cannot replace or delete a file another thread has open, so every read, replace and delete of
# a session picture takes this lock. Only the file access is inside it, not the (slow) PNG decoding.
FILE_LOCK = threading.Lock()


class Cancelled(Exception):
    """Raised inside a background task whose result is no longer wanted."""


def read_image(path, mode="RGB"):
    with FILE_LOCK:
        with open(path, "rb") as f:
            data = f.read()
    with Image.open(io.BytesIO(data)) as im:
        return im.convert(mode)


def write_png(img, path, level=3, info=None, wanted=None):
    """Writes through a temporary file, so an interrupted save never leaves a truncated PNG.
    wanted(): asked right before the file is put in place; False drops it."""
    tmp = path + ".tmp"
    img.save(tmp, "PNG", compress_level=level, pnginfo=info)
    with FILE_LOCK:
        if wanted is not None and not wanted():
            os.remove(tmp)
            return False
        os.replace(tmp, path)
    return True


def remove_file(path):
    with FILE_LOCK:
        try:
            os.remove(path)
        except OSError:
            pass


# --------------------------------------------------------------------------- thumbnails on disk
def read_thumb(path, key):
    """The saved thumbnail, or None when there is none or it shows an older state (key differs)."""
    try:
        with FILE_LOCK:
            with open(path, "rb") as f:
                data = f.read()
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            return im.convert("RGB") if im.info.get("mc_key") == key else None
    except Exception:
        return None


def write_thumb(img, path, key, wanted=None):
    info = PngImagePlugin.PngInfo()
    info.add_text("mc_key", key)
    try:
        write_png(img, path, info=info, wanted=wanted)
    except OSError as ex:
        print("thumbnail save", ex)


# --------------------------------------------------------------------------- worker threads
class Worker:
    """Runs functions one after the other in one thread."""

    def __init__(self, name):
        self.q = queue.Queue()
        threading.Thread(target=self._run, name=name, daemon=True).start()

    def submit(self, fn):
        self.q.put(fn)

    def _run(self):
        while True:
            fn = self.q.get()
            try:
                fn()
            except Exception:
                traceback.print_exc()
            fn = None       # do not keep the pictures of the last task alive while waiting


class Loader:
    """Makes board cells and thumbnails, cells first. A task is a function returning the message to post
    (or None). set_cells replaces the cells still waiting, so a zoom or a resize never leaves a queue
    of outdated ones behind."""

    def __init__(self, post):
        self.post = post
        self.cells, self.thumbs = {}, {}
        self.current = None
        self.cv = threading.Condition()
        threading.Thread(target=self._run, name="loader", daemon=True).start()

    def set_cells(self, tasks):
        with self.cv:
            self.cells = {k: t for k, t in tasks.items() if k != self.current}
            self.cv.notify()

    def add_thumb(self, key, task):
        with self.cv:
            self.thumbs[key] = task         # replaces an older request for the same screenshot
            self.cv.notify()

    def _run(self):
        while True:
            with self.cv:
                self.current = None
                while not self.cells and not self.thumbs:
                    self.cv.wait()
                src = self.cells or self.thumbs
                key = next(iter(src))
                task = src.pop(key)
                if src is self.cells:
                    self.current = key
            try:
                msg = task()
                if msg is not None:
                    self.post(msg)
            except Exception:
                traceback.print_exc()
            task = msg = None


# --------------------------------------------------------------------------- freeze log
class HangWatch:
    """Notes in a local text file when the window stopped answering, for how long and which function
    was running. No pictures, no file names, no texts; nothing is sent anywhere."""

    AFTER = 4.0                 # seconds without a sign of life before asking Windows
    MAX_SIZE = 200_000
    SAMPLES = (0, 5, 15, 30, 60, 120)     # seconds into the freeze at which the running function is noted

    def __init__(self, path, hwnd=0, version=""):
        self.path, self.hwnd, self.version = path, hwnd, version
        self.info = "starting"
        self.last = time.monotonic()
        self.main = threading.get_ident()
        self.closed = False
        threading.Thread(target=self._run, name="hangwatch", daemon=True).start()

    def beat(self, info=None):
        self.last = time.monotonic()
        if info is not None:
            self.info = info

    def close(self):
        self.closed = True

    def _hung(self):
        """Windows' own opinion: an open message box or print dialog also stops the beats, but is no freeze."""
        if sys.platform != "win32" or not self.hwnd:
            return True
        import ctypes
        from ctypes import wintypes
        fn = ctypes.WinDLL("user32").IsHungAppWindow
        fn.argtypes, fn.restype = [wintypes.HWND], wintypes.BOOL
        return bool(fn(self.hwnd))

    def _stack(self):
        frame = sys._current_frames().get(self.main)
        rows = traceback.extract_stack(frame)[-14:] if frame else []
        return "\n".join(f"    {os.path.basename(r.filename)}:{r.lineno} {r.name}" for r in rows)

    def _write(self, text):
        try:
            if os.path.exists(self.path) and os.path.getsize(self.path) > self.MAX_SIZE:
                with open(self.path, encoding="utf-8", errors="replace") as f:
                    keep = f.read()[-self.MAX_SIZE // 2:]
                with open(self.path, "w", encoding="utf-8") as f:
                    f.write(keep)
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass

    def _run(self):
        since, noted, stack = None, 0, ""        # since: the beat after which the window froze
        while not self.closed:
            time.sleep(0.5)
            now, last = time.monotonic(), self.last
            if since is not None and last != since:
                self._write(f"  answered again after about {last - since:.0f} s")
                since = None
            if self.closed or now - last < self.AFTER:
                continue
            if since is None:
                if not self._hung() or self.last != last:
                    continue
                since, noted, stack = last, 0, ""
                self._write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  v{self.version}  not responding  ({self.info})")
                start = now
            if noted < len(self.SAMPLES) and now - start >= self.SAMPLES[noted]:
                noted += 1
                s = self._stack()
                if s != stack:
                    stack = s
                    self._write(f"  after {now - last:.0f} s, running:\n{s}")
