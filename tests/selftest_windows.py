"""Checks the Windows-only parts of the optional features on a real Windows machine (used in CI).
Run:  python tests/selftest_windows.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import extras  # noqa: E402

im = extras.grab_box((0, 0, 320, 200))
assert im.size == (320, 200), im.size
print("grab_box OK", im.size, "virtual screen", extras.virtual_screen())

img = Image.new("RGB", (900, 160), "white")
d = ImageDraw.Draw(img)
font = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf"), 40)
d.text((20, 20), "Hello MultiCapture 2026", fill="black", font=font)
d.text((20, 90), "Optical character test", fill="black", font=font)
r = extras.run_ocr(img)
print("OCR result:", r)
if r["error"] or r["nolang"]:
    print("OCR not usable on this machine (no OCR language or no WinRT) - skipped")
else:
    assert "MultiCapture" in r["text"], r["text"]
    print("OCR OK")

# Start-menu shortcut for running from source: MultiCapture icon + the app's taskbar ID
import subprocess  # noqa: E402
import tempfile  # noqa: E402

root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
appdata = tempfile.mkdtemp(prefix="mc_lnk_")
progs = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs")
os.makedirs(progs)
pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
env = dict(os.environ, APPDATA=appdata)
out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                      os.path.join(root_dir, "install_shortcut.ps1"), "-Source", "-Python", pyw],
                     env=env, capture_output=True, text=True)
print(out.stdout, out.stderr)
assert out.returncode == 0, out.returncode
lnk = os.path.join(progs, "MultiCapture.lnk")
assert os.path.exists(lnk)
q = ("(New-Object -ComObject Shell.Application).NameSpace('%s').ParseName('MultiCapture.lnk')"
     ".ExtendedProperty('System.AppUserModel.ID')" % progs)
aumid = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, text=True).stdout.strip()
assert aumid == "MultiCapture.Dev", repr(aumid)
print("source shortcut OK", aumid)

# only one running copy: a second start brings the first window to the front and exits
import ctypes  # noqa: E402
import ctypes.wintypes as wt  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
import tkinter as tk  # noqa: E402

u32 = ctypes.windll.user32
APP = os.path.join(root_dir, "multicapture.py")


def start(data):
    return subprocess.Popen([sys.executable, APP], env=dict(os.environ, APPDATA=data))


def new_data():
    d = tempfile.mkdtemp(prefix="mc_one_")
    os.makedirs(os.path.join(d, "MultiCapture"))
    with open(os.path.join(d, "MultiCapture", "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"guide_shown": True, "ask_on_close": False}, f)
    return d


def windows():
    """Visible top-level windows from front to back: [(hwnd, pid, title)]."""
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(h, _):
        if u32.IsWindowVisible(wt.HWND(h)):
            pid, buf = wt.DWORD(), ctypes.create_unicode_buffer(200)
            u32.GetWindowThreadProcessId(wt.HWND(h), ctypes.byref(pid))
            u32.GetWindowTextW(wt.HWND(h), buf, 200)
            out.append((h, pid.value, buf.value))
        return True
    u32.EnumWindows(each, 0)
    return out


def main_window(proc, limit=40):
    end = time.time() + limit
    while time.time() < end:
        assert proc.poll() is None, f"app exited with {proc.returncode}"
        for h, pid, title in windows():
            if pid == proc.pid and title == "MultiCapture":
                return h
        time.sleep(0.2)
    raise AssertionError("no main window")


data, other = new_data(), new_data()
procs = []
try:
    one = start(data)
    procs.append(one)
    hwnd = main_window(one)
    time.sleep(1.5)

    cover = tk.Tk()                       # another program's window over the app
    cover.title("cover")
    cover.geometry("1600x1000+0+0")
    cover.lift()
    cover.update()
    order = [h for h, _, _ in windows()]
    ch = int(cover.wm_frame(), 16)
    assert order.index(ch) < order.index(hwnd), "the test window should be in front first"
    two = start(data)
    procs.append(two)
    assert two.wait(30) == 0
    time.sleep(0.8)
    order = [h for h, _, _ in windows()]
    assert order.index(hwnd) < order.index(ch), "the app did not come to the front"
    assert one.poll() is None
    print("second start -> first window in front OK; foreground:", u32.GetForegroundWindow() == hwnd)

    u32.ShowWindow(wt.HWND(hwnd), 3)      # maximized, then minimized
    time.sleep(0.5)
    u32.ShowWindow(wt.HWND(hwnd), 6)
    time.sleep(0.5)
    assert u32.IsIconic(wt.HWND(hwnd))
    two = start(data)
    procs.append(two)
    assert two.wait(30) == 0
    time.sleep(0.8)
    assert not u32.IsIconic(wt.HWND(hwnd)) and u32.IsZoomed(wt.HWND(hwnd)), "not restored as it was"
    print("minimized window restored (maximized) OK")

    three = start(other)                  # other data folder: may run side by side
    procs.append(three)
    main_window(three)
    assert one.poll() is None
    print("other data folder OK")

    u32.PostMessageW(wt.HWND(hwnd), 0x10, 0, 0)     # closing: a new start must open a new window
    four = start(data)
    procs.append(four)
    assert one.wait(30) == 0
    main_window(four)
    print("start while closing OK")

    four.kill()                           # crashed copy: the next one starts normally
    four.wait()
    five = start(data)
    procs.append(five)
    main_window(five)
    print("start after a crash OK")
    cover.destroy()
finally:
    for p in procs:
        if p.poll() is None:
            p.kill()
