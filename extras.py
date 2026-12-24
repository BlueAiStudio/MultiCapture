# -*- coding: utf-8 -*-
"""
Optional extra features for MultiCapture. Each one is off by default and is switched on in
Options -> Extra features:

* Pin to screen   - a screenshot floats above all windows (move, zoom, opacity)
* Text recognition (OCR) - uses the OCR engine built into Windows 10/11 (offline, no download)
* Scrolling capture - captures a region while it scrolls and stitches the frames into one image
* Screen recording - records a region of the screen to an animated GIF or an MP4 video

Nothing here adds a required dependency: only Pillow, Tkinter, ctypes and the Windows PowerShell
that ships with Windows (for the OCR bridge). MP4 needs an ffmpeg program: the one bundled by the
optional imageio-ffmpeg package (included in the .exe build), one next to the app, or one on PATH.
Sound in MP4 recordings (microphone, system sound) uses the optional PyAudioWPatch package
(WASAPI). Without these, recordings can still be saved as GIF / without sound. The stitching code is pure Python so it can be tested
on any platform.
"""
import base64
import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import zlib
from tkinter import ttk

from PIL import Image, ImageChops, ImageDraw, ImageTk

from i18n import tr

IS_WIN = sys.platform == "win32"

ACCENT = "#2563EB"
BAR_BG = "#111827"
BAR_FG = "#F9FAFB"
BAR_HOVER = "#374151"
REC_RED = "#DC2626"
UI = ("Segoe UI", 9)
UI_B = ("Segoe UI Semibold", 9)

# --------------------------------------------------------------------------- Win32 helpers
if IS_WIN:
    import ctypes.wintypes as wt

    _u32 = ctypes.windll.user32
    _g32 = ctypes.windll.gdi32
    _u32.GetDC.restype = ctypes.c_void_p
    _u32.GetDC.argtypes = [ctypes.c_void_p]
    _u32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _u32.WindowFromPoint.restype = ctypes.c_void_p
    _u32.WindowFromPoint.argtypes = [wt.POINT]
    _u32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    _u32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    _u32.GetAsyncKeyState.restype = ctypes.c_short
    _g32.CreateCompatibleDC.restype = ctypes.c_void_p
    _g32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    _g32.CreateCompatibleBitmap.restype = ctypes.c_void_p
    _g32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    _g32.SelectObject.restype = ctypes.c_void_p
    _g32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _g32.BitBlt.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _g32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint,
                               ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    _g32.DeleteObject.argtypes = [ctypes.c_void_p]
    _g32.DeleteDC.argtypes = [ctypes.c_void_p]

    class _BMIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]


def grab_box(box):
    """Grabs one screen rectangle (absolute virtual-screen pixels) much faster than grabbing all screens."""
    l, t, r, b = box
    w, h = r - l, b - t
    if not IS_WIN:
        from PIL import ImageGrab
        return ImageGrab.grab(bbox=box).convert("RGB")
    hdc = _u32.GetDC(None)
    mdc = _g32.CreateCompatibleDC(hdc)
    bmp = _g32.CreateCompatibleBitmap(hdc, w, h)
    old = _g32.SelectObject(mdc, bmp)
    try:
        if not _g32.BitBlt(mdc, 0, 0, w, h, hdc, l, t, 0x00CC0020):   # SRCCOPY
            raise OSError("BitBlt failed")
        bi = _BMIH()
        bi.biSize = ctypes.sizeof(_BMIH)
        bi.biWidth, bi.biHeight, bi.biPlanes, bi.biBitCount = w, -h, 1, 32   # top-down, BGRA
        buf = ctypes.create_string_buffer(w * h * 4)
        if not _g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0):
            raise OSError("GetDIBits failed")
        return Image.frombytes("RGB", (w, h), buf.raw, "raw", "BGRX")
    finally:
        _g32.SelectObject(mdc, old)
        _g32.DeleteObject(bmp)
        _g32.DeleteDC(mdc)
        _u32.ReleaseDC(None, hdc)


def virtual_screen():
    if not IS_WIN:
        return 0, 0, 1920, 1080
    return (_u32.GetSystemMetrics(76), _u32.GetSystemMetrics(77),
            _u32.GetSystemMetrics(78), _u32.GetSystemMetrics(79))


def cursor_pos():
    if not IS_WIN:
        return None
    p = wt.POINT()
    return (p.x, p.y) if _u32.GetCursorPos(ctypes.byref(p)) else None


def cursor_into(box):
    """Puts the mouse pointer in the middle of a screen rectangle (unless it is already inside), so that
    wheel input goes to the window there. Many apps (Chrome, Edge, Office) ignore a posted WM_MOUSEWHEEL."""
    if not IS_WIN:
        return
    l, t, r, b = box
    cur = cursor_pos()
    if cur and l <= cur[0] < r and t <= cur[1] < b:
        return
    _u32.SetCursorPos((l + r) // 2, (t + b) // 2)


def esc_pressed():
    """True if Esc was pressed since the last call, whichever window has the focus."""
    return IS_WIN and bool(_u32.GetAsyncKeyState(0x1B) & 0x0001)


def exclude_from_capture(win):
    """Hides our own control windows from screen grabs (Windows 10 2004+; ignored elsewhere)."""
    if not IS_WIN:
        return
    try:
        win.update_idletasks()
        _u32.SetWindowDisplayAffinity(ctypes.c_void_p(int(win.wm_frame(), 16)), 0x11)   # WDA_EXCLUDEFROMCAPTURE
    except Exception:
        pass


def send_wheel(box, notches):
    """Scrolls the window under the region down by a number of wheel notches (up if negative).
    Fractions of a notch are sent as a smaller wheel delta: browsers and most modern apps scroll
    by that fraction, which helps with grids that jump a whole screen per notch."""
    if not IS_WIN:
        return
    l, t, r, b = box
    cx, cy = (l + r) // 2, (t + b) // 2
    delta = -int(round(120 * notches))
    cur = cursor_pos()
    if cur and l <= cur[0] < r and t <= cur[1] < b:
        _u32.mouse_event(0x0800, 0, 0, ctypes.c_uint32(delta & 0xFFFFFFFF), 0)   # MOUSEEVENTF_WHEEL
        return
    hwnd = _u32.WindowFromPoint(wt.POINT(cx, cy))
    if hwnd:
        wparam = (delta & 0xFFFF) << 16
        lparam = ((cy & 0xFFFF) << 16) | (cx & 0xFFFF)
        _u32.PostMessageW(hwnd, 0x020A, wparam, lparam)   # WM_MOUSEWHEEL


def draw_cursor(img, x, y, k=1.0):
    """Draws a simple arrow pointer (screen grabs do not contain the mouse cursor)."""
    s = 1.3 * k
    pts = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]
    pts = [(x + px * s, y + py * s) for px, py in pts]
    d = ImageDraw.Draw(img)
    d.polygon(pts, fill="white", outline="black")


# --------------------------------------------------------------------------- small UI pieces
def _bar_button(parent, text, cmd, bg=BAR_BG, fg=BAR_FG, hover=BAR_HOVER):
    b = tk.Label(parent, text=text, bg=bg, fg=fg, font=UI_B, padx=10, pady=4, cursor="hand2")
    b.bind("<Button-1>", lambda e: cmd())
    b.bind("<Enter>", lambda e: b.configure(bg=hover))
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b


class RegionFrame:
    """A thin coloured frame drawn just outside a screen rectangle (never inside the grab)."""

    def __init__(self, master, box, color, t=3):
        l, tp, r, b = box
        self.wins = []
        for x, y, w, h in ((l - t, tp - t, r - l + 2 * t, t), (l - t, b, r - l + 2 * t, t),
                           (l - t, tp, t, b - tp), (r, tp, t, b - tp)):
            win = tk.Toplevel(master)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=color)
            win.geometry(f"{max(1, w)}x{max(1, h)}{x:+d}{y:+d}")
            exclude_from_capture(win)
            self.wins.append(win)

    def destroy(self):
        for w in self.wins:
            try:
                w.destroy()
            except tk.TclError:
                pass


class FloatBar:
    """Small dark control bar placed next to the region being captured or recorded."""

    def __init__(self, master, box, buttons, dot=None):
        self.win = tk.Toplevel(master)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=BAR_BG)
        f = tk.Frame(self.win, bg=BAR_BG, padx=6, pady=4)
        f.pack()
        if dot:
            tk.Label(f, text="●", fg=dot, bg=BAR_BG, font=("Segoe UI", 11)).pack(side="left", padx=(2, 0))
        self.label = tk.Label(f, text="", bg=BAR_BG, fg=BAR_FG, font=UI, padx=6)
        self.label.pack(side="left")
        self.buttons = {}
        for key, text, cmd in buttons:
            b = _bar_button(f, text, cmd)
            b.pack(side="left", padx=2)
            self.buttons[key] = b
        self.win.update_idletasks()
        bw, bh = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        vx, vy, vw, vh = virtual_screen()
        l, t, r, b = box
        x = min(max(vx, r - bw), vx + vw - bw)
        if b + 8 + bh <= vy + vh:
            y = b + 8
        elif t - 8 - bh >= vy:
            y = t - 8 - bh
        else:                       # region covers the screen: sit inside it (hidden from the grab)
            y = b - bh - 12
            x = r - bw - 12
        self.win.geometry(f"{x:+d}{y:+d}")
        exclude_from_capture(self.win)

    def set(self, text):
        self.label.configure(text=text)

    def destroy(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass


# =========================================================================== PIN TO SCREEN
class PinWindow:
    """A screenshot floating above all windows. Drag = move, wheel = zoom, Ctrl+wheel = opacity,
    double-click or Esc = close, right-click = menu."""

    def __init__(self, master, img, copy_fn=None, save_fn=None, on_close=None, pos=None):
        self.img, self.copy_fn, self.save_fn, self.on_close = img, copy_fn, save_fn, on_close
        self.zoom, self.alpha = 1.0, 1.0
        w = self.win = tk.Toplevel(master)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=ACCENT, padx=1, pady=1)
        self.c = tk.Canvas(w, highlightthickness=0, bd=0, cursor="fleur", bg="white")
        self.c.pack()
        self._show()
        vx, vy, vw, vh = virtual_screen()
        if pos is None:
            p = cursor_pos() or (vx + 100, vy + 100)
            pos = (p[0] - 24, p[1] - 24)
        x = min(max(vx, int(pos[0])), vx + vw - 80)
        y = min(max(vy, int(pos[1])), vy + vh - 80)
        w.geometry(f"{x:+d}{y:+d}")
        for seq, fn in (("<ButtonPress-1>", self._press), ("<B1-Motion>", self._drag),
                        ("<Double-Button-1>", lambda e: self.close()), ("<MouseWheel>", self._wheel),
                        ("<ButtonPress-3>", self._menu)):
            self.c.bind(seq, fn)
        w.bind("<Escape>", lambda e: self.close())
        w.bind("<Control-c>", lambda e: self.copy_fn and self.copy_fn(self.img))
        w.after(50, w.focus_force)

    def _show(self):
        iw, ih = self.img.size
        w, h = max(8, int(iw * self.zoom)), max(8, int(ih * self.zoom))
        im = self.img if (w, h) == (iw, ih) else self.img.resize((w, h), Image.LANCZOS if self.zoom < 1 else Image.BILINEAR)
        self.photo = ImageTk.PhotoImage(im)
        self.c.configure(width=w, height=h)
        self.c.delete("all")
        self.c.create_image(0, 0, anchor="nw", image=self.photo)

    def _press(self, e):
        self._off = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())
        self.win.focus_force()

    def _drag(self, e):
        self.win.geometry(f"{e.x_root - self._off[0]:+d}{e.y_root - self._off[1]:+d}")

    def _wheel(self, e):
        up = e.delta > 0
        if e.state & 0x4:
            self.set_alpha(self.alpha + (0.1 if up else -0.1))
        else:
            self.set_zoom(self.zoom * (1.1 if up else 1 / 1.1))
        return "break"

    def set_zoom(self, z):
        self.zoom = min(4.0, max(0.1, z))
        self._show()

    def set_alpha(self, a):
        self.alpha = min(1.0, max(0.2, a))
        self.win.attributes("-alpha", self.alpha)

    def _menu(self, e):
        m = tk.Menu(self.win, tearoff=0, font=UI)
        if self.copy_fn:
            m.add_command(label=tr("Copy"), command=lambda: self.copy_fn(self.img), accelerator="Ctrl+C")
        if self.save_fn:
            m.add_command(label=tr("Save as…"), command=lambda: self.save_fn(self.img))
        m.add_separator()
        m.add_command(label=tr("Actual size"), command=lambda: self.set_zoom(1.0))
        om = tk.Menu(m, tearoff=0, font=UI)
        for a in (1.0, 0.8, 0.6, 0.4):
            om.add_command(label=f"{int(a * 100)} %", command=lambda v=a: self.set_alpha(v))
        m.add_cascade(label=tr("Opacity"), menu=om)
        m.add_separator()
        m.add_command(label=tr("Close"), command=self.close, accelerator="Esc")
        if self.on_close:
            m.add_command(label=tr("Close all pinned images"), command=lambda: self.on_close(None))
        m.tk_popup(e.x_root, e.y_root)

    def close(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close(self)


# =========================================================================== OCR
# Windows PowerShell 5.1 (part of every Windows 10/11) can call the WinRT OCR engine directly.
# Inputs come in through environment variables, the result is written to a UTF-8 file.
_PS_OCR = r"""
$ErrorActionPreference = 'Stop'
$sb = New-Object System.Text.StringBuilder
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
  $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
  $null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
  $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
  function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $null = $task.Wait(-1)
    $task.Result
  }
  $langs = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag })
  [void]$sb.AppendLine('##LANGS:' + ($langs -join '|'))
  $engine = $null
  if ($env:MC_OCR_LANG) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($env:MC_OCR_LANG))
  }
  if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
  if (-not $engine -and $langs.Count -gt 0) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($langs[0]))
  }
  if (-not $engine) {
    [void]$sb.AppendLine('##NOLANG')
  } else {
    [void]$sb.AppendLine('##USED:' + $engine.RecognizerLanguage.LanguageTag)
    foreach ($p in ($env:MC_OCR_IMGS -split '\|')) {
      $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
      $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
      $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
      $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
      $res = Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
      foreach ($l in $res.Lines) { [void]$sb.AppendLine($l.Text) }
      $stream.Dispose()
    }
  }
} catch {
  [void]$sb.AppendLine('##ERROR:' + $_.Exception.Message)
}
[IO.File]::WriteAllText($env:MC_OCR_OUT, $sb.ToString(), (New-Object System.Text.UTF8Encoding $false))
"""

_CJK = "\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f\uac00-\ud7af"
_CJK_GAP = re.compile(f"(?<=[{_CJK}]) +(?=[{_CJK}])")
OCR_MAX_SIDE = 4000


def tidy_ocr_line(line):
    """Windows OCR puts a space between every Chinese / Japanese character - remove those."""
    return _CJK_GAP.sub("", line.strip())


def _blank_row(img, y):
    lo_hi = img.crop((0, y, img.width, y + 1)).getextrema()
    return lo_hi[0] == lo_hi[1]


def ocr_chunks(img):
    """Upscales small images (better accuracy on small UI text) and splits tall ones into pieces
    the OCR engine accepts, cutting on blank rows where possible so no text line is cut in half."""
    img = img.convert("RGB")
    scale = 2.0 if img.width <= 1800 and img.height <= 6000 else 1.0
    if img.width * scale > OCR_MAX_SIDE:
        scale = OCR_MAX_SIDE / img.width
    if scale != 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    gray = img.convert("L")
    out, y0 = [], 0
    while img.height - y0 > OCR_MAX_SIDE:
        cut = y0 + OCR_MAX_SIDE
        for y in range(cut - 1, cut - 400, -1):
            if _blank_row(gray, y):
                cut = y
                break
        out.append(img.crop((0, y0, img.width, cut)))
        y0 = cut
    out.append(img.crop((0, y0, img.width, img.height)) if y0 else img)
    return out


def parse_ocr_output(raw):
    langs, used, err, nolang, lines = [], "", "", False, []
    for line in raw.splitlines():
        if line.startswith("##LANGS:"):
            langs = [x for x in line[8:].split("|") if x]
        elif line.startswith("##USED:"):
            used = line[7:]
        elif line.startswith("##ERROR:"):
            err = line[8:]
        elif line.startswith("##NOLANG"):
            nolang = True
        else:
            lines.append(tidy_ocr_line(line))
    return {"text": "\n".join(lines).strip(), "langs": langs, "used": used, "error": err, "nolang": nolang}


def run_ocr(img, lang=""):
    """Runs Windows OCR on a PIL image. Returns a dict: text, langs, used, error, nolang."""
    if not IS_WIN:
        return {"text": "", "langs": [], "used": "", "error": "Windows only", "nolang": False}
    tmp = tempfile.mkdtemp(prefix="mc_ocr_")
    try:
        paths = []
        for i, part in enumerate(ocr_chunks(img)):
            p = os.path.join(tmp, f"part{i}.png")
            part.save(p, compress_level=1)
            paths.append(p)
        out = os.path.join(tmp, "out.txt")
        env = dict(os.environ, MC_OCR_IMGS="|".join(paths), MC_OCR_OUT=out, MC_OCR_LANG=lang or "")
        ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                          "powershell.exe")
        if not os.path.exists(ps):
            ps = "powershell.exe"
        enc = base64.b64encode(_PS_OCR.encode("utf-16-le")).decode("ascii")
        subprocess.run([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
                       env=env, timeout=120, capture_output=True, creationflags=0x08000000)   # CREATE_NO_WINDOW
        if not os.path.exists(out):
            return {"text": "", "langs": [], "used": "", "error": tr("Windows OCR is not available on this computer."),
                    "nolang": False}
        with open(out, encoding="utf-8-sig") as f:
            return parse_ocr_output(f.read())
    except Exception as ex:
        return {"text": "", "langs": [], "used": "", "error": str(ex), "nolang": False}
    finally:
        for name in os.listdir(tmp):
            try:
                os.remove(os.path.join(tmp, name))
            except OSError:
                pass
        try:
            os.rmdir(tmp)
        except OSError:
            pass


class OcrDialog:
    """Shows the recognised text (editable), copies it to the clipboard, lets you switch language."""

    def __init__(self, master, img, lang="", on_lang=None, k=1.0):
        self.master, self.img, self.on_lang = master, img, on_lang
        self.result = None
        w = self.win = tk.Toplevel(master)
        w.title(tr("Text recognition (OCR)"))
        w.configure(bg="white")
        w.geometry(f"{int(560 * k)}x{int(440 * k)}+{master.winfo_rootx() + 120}+{master.winfo_rooty() + 80}")
        w.transient(master)
        top = tk.Frame(w, bg="white")
        top.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(top, text=tr("Language"), bg="white", fg="#111827", font=UI).pack(side="left")
        self.auto = tr("Auto")
        self.lang_var = tk.StringVar(value=lang or self.auto)
        self.lang_cb = ttk.Combobox(top, textvariable=self.lang_var, state="readonly", width=14,
                                    values=[self.auto] + ([lang] if lang else []))
        self.lang_cb.pack(side="left", padx=6)
        self.lang_cb.bind("<<ComboboxSelected>>", lambda e: self._lang_changed())
        _bar_button(top, tr("Close"), w.destroy, bg="#F3F4F6", fg="#111827", hover="#E5E7EB").pack(side="right")
        _bar_button(top, tr("Copy text"), self.copy, bg=ACCENT, fg="white", hover="#1D4ED8").pack(side="right", padx=6)
        fr = tk.Frame(w, bg="white")
        fr.pack(fill="both", expand=True, padx=12)
        sb = ttk.Scrollbar(fr, orient="vertical")
        self.text = tk.Text(fr, wrap="word", font=("Segoe UI", 10), relief="solid", bd=1, padx=6, pady=4,
                            yscrollcommand=sb.set, undo=True)
        sb.configure(command=self.text.yview)
        sb.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)
        self.status = tk.Label(w, text="", bg="white", fg="#6B7280", font=("Segoe UI", 8), anchor="w")
        self.status.pack(fill="x", padx=12, pady=(4, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        self.run()

    def _lang_changed(self):
        v = self.lang_var.get()
        lang = "" if v == self.auto else v
        if self.on_lang:
            self.on_lang(lang)
        self.run()

    def run(self):
        v = self.lang_var.get()
        lang = "" if v == self.auto else v
        self.status.configure(text=tr("Recognising text…"))
        self.text.delete("1.0", "end")
        self.result = None
        threading.Thread(target=lambda: setattr(self, "result", run_ocr(self.img, lang)), daemon=True).start()
        self._wait()

    def _wait(self):
        try:
            if not self.win.winfo_exists():
                return
        except tk.TclError:
            return
        if self.result is None:
            self.win.after(120, self._wait)
            return
        r = self.result
        if r["langs"]:
            self.lang_cb.configure(values=[self.auto] + r["langs"])
        if r["error"]:
            self.status.configure(text=tr("OCR failed: {e}", e=r["error"]), fg="#B91C1C")
        elif r["nolang"]:
            self.status.configure(text=tr("No OCR language is installed. Add one in Windows Settings → Time & language → "
                                          "Language & region (a language with “Optical character recognition”)."),
                                  fg="#B91C1C", wraplength=self.win.winfo_width() - 24, justify="left")
        elif not r["text"]:
            self.status.configure(text=tr("No text found."), fg="#6B7280")
        else:
            self.text.insert("1.0", r["text"])
            self.copy(quiet=True)
            self.status.configure(text=tr("{n} lines · language {lang} · copied to the clipboard",
                                          n=r["text"].count("\n") + 1, lang=r["used"]), fg="#15803D")

    def copy(self, quiet=False):
        txt = self.text.get("1.0", "end-1c")
        if not txt.strip():
            return
        self.win.clipboard_clear()
        self.win.clipboard_append(txt)
        if not quiet:
            self.status.configure(text=tr("✓ Text copied"), fg="#15803D")


# =========================================================================== SCROLLING CAPTURE
def row_sigs(img):
    """One signature per pixel row (ignores the right edge, where the scrollbar thumb moves)."""
    g = img.convert("L")
    if g.width > 120:
        g = g.crop((0, 0, g.width - max(16, g.width // 40), g.height))
    cols = min(64, g.width)
    g = g.resize((cols, g.height), Image.BOX).point(lambda v: v >> 3)
    data = g.tobytes()
    sigs, info = [], []
    for y in range(g.height):
        row = data[y * cols:(y + 1) * cols]
        sigs.append(hash(row))
        info.append(row.count(row[0]) < cols)      # False for blank (single-colour) rows
    return sigs, info


def _bad_runs(rows, gap=6):
    """Number of separate bands formed by the given (sorted) row numbers, joining bands closer than gap."""
    runs, last = 0, None
    for j in rows:
        if last is None or j - last > gap:
            runs += 1
        last = j
    return runs


def find_shift(prev, cur):
    """How far the content moved up between two frames.
    Returns (d, lo, hi): d = shift in pixels (0 = no change), rows lo..hi are the part that scrolls
    (rows above lo / below hi stay fixed, e.g. a sticky header or footer). None if no match.
    Bands that change by themselves (a scrolling logo strip, a carousel, a video) are tolerated:
    they may fail to match as long as the rest of the frame matches."""
    ps, pi = prev
    cs, ci = cur
    n = min(len(ps), len(cs))
    top = 0
    while top < n and ps[top] == cs[top]:
        top += 1
    if top == n:
        return 0, 0, n
    bot = 0
    while bot < n - top and ps[n - 1 - bot] == cs[n - 1 - bot]:
        bot += 1
    lo, hi = top, n - bot
    # Vote with row *transitions* (row j differs from row j-1): far more distinctive than single rows,
    # because a line of text or a flat block repeats the same row many times.
    pos = {}
    for j in range(lo + 1, hi):
        if cs[j] != cs[j - 1] and (ci[j] or ci[j - 1]):
            pos.setdefault((cs[j - 1], cs[j]), []).append(j)
    votes = {}
    for i in range(lo + 1, hi):
        if ps[i] == ps[i - 1] or not (pi[i] or pi[i - 1]):
            continue
        js = pos.get((ps[i - 1], ps[i]))
        if not js or len(js) > 8:
            continue
        for j in js:
            d = i - j
            if d > 0:
                votes[d] = votes.get(d, 0) + 1
    m = hi - lo
    for d in sorted(votes, key=lambda x: (-votes[x], x))[:6]:
        if m - d < max(6, m // 12):
            continue
        tot = ok = 0
        bad = []
        for j in range(lo, hi - d):
            if ci[j] or pi[j + d]:
                tot += 1
                if cs[j] == ps[j + d]:
                    ok += 1
                else:
                    bad.append(j)
        if tot >= 4 and ok >= 0.85 * tot:
            return d, lo, hi
        # An animated band inside the moving part: the rest matches, the misses sit in a few bands
        runs = _bad_runs(bad)
        if ok >= 24 and (ok >= 0.6 * tot and runs <= 3 or ok >= 0.35 * tot and runs == 1):
            return d, lo, hi
    # Nothing scrolled, only one band changed by itself (e.g. a logo strip at the end of the page):
    # the page did not move.
    still = sum(1 for j in range(n) if (j < lo or j >= hi) and ci[j])
    if m <= 0.4 * n and still >= 24:
        return 0, 0, n
    return None


def _small_gray(img):
    """Grey copy squeezed to at most 96 columns (rows stay 1:1), for the tolerant match."""
    g = img.convert("L")
    if g.width > 120:
        g = g.crop((0, 0, g.width - max(16, g.width // 40), g.height))
    return g.resize((min(96, g.width), g.height), Image.BOX)


def fuzzy_shift(prev, cur, max_err=3.0):
    """Like find_shift, for frames whose pixels are not quite the same from one grab to the next
    (pictures and video thumbnails that the page re-renders, so that no row matches exactly).
    Tries every shift and keeps the one where the overlap differs least on average (0..255 scale).
    Returns (d, lo, hi) with d >= 0 (0 = did not move), or None."""
    a, b = _small_gray(prev), _small_gray(cur)
    n = min(a.height, b.height)
    w = a.width
    # Fixed rows at the top / bottom (header, footer): nearly the same in both frames
    rows = ImageChops.difference(a.crop((0, 0, w, n)), b.crop((0, 0, w, n))).resize((1, n), Image.BOX).tobytes()
    lo = 0
    while lo < n and rows[lo] <= 1:
        lo += 1
    if lo == n:
        return 0, 0, n
    hi = n
    while hi > lo and rows[hi - 1] <= 1:
        hi -= 1
    m = hi - lo
    if m < 24:
        return None
    best = []
    for d in range(0, m - max(12, m // 8)):
        da = a.crop((0, lo + d, w, hi))
        db = b.crop((0, lo, w, hi - d))
        diff = ImageChops.difference(da, db).histogram()
        err = sum(i * c for i, c in enumerate(diff)) / (w * (m - d))
        best.append((err, d))
    best.sort()
    err, d = best[0]
    if err > max_err:
        return None
    # A plain page (blank, or the same row over and over) matches at many shifts: refuse to guess
    others = [e for e, dd in best[1:] if abs(dd - d) > 3]
    if others and others[0] < max(0.5, 2 * err):
        return None
    return d, lo, hi


def moving_span(a, b, pad=8):
    """(x0, x1) of the columns that changed between two frames, or None if nothing changed.
    Used to find the one panel that scrolls when the region also covers parts that stay still
    (a side pane, a dialog's comment column...)."""
    diff = ImageChops.difference(a.convert("L"), b.convert("L")).point(lambda v: 255 if v > 24 else 0)
    box = diff.getbbox()
    if not box:
        return None
    return max(0, box[0] - pad), min(a.width, box[2] + pad)


class Stitcher:
    """Builds one tall image from frames of a region that scrolls downwards.
    If only part of the width scrolls (an inner panel), the result keeps only that part."""

    def __init__(self, first, max_h=20000):
        self.x0, self.x1 = 0, first.width
        self.span_known = False
        self.w = first.width
        self.strips = [first]
        self.last, self.last_sig = first, row_sigs(first)
        self.done = first.height      # rows of the last frame already in the result
        self.top = 0                  # first row of the last frame that the last strip holds
        self.height = first.height
        self.matched = False
        self.max_h = max_h

    def add(self, img):
        """Returns 'same', 'added', 'lost' (no overlap found - scroll back / slower) or 'full'."""
        if not self.span_known:
            span = moving_span(self.last, img)
            if span is None:
                return "same"
            x0, x1 = span
            if not 60 <= x1 - x0 < 0.75 * img.width:    # most of the width: take all (a column may change little)
                x0, x1 = 0, img.width
            # Only an inner panel moves: keep just that panel. Decided at the first real scroll, so an
            # animation that plays before anything scrolls (a carousel, a logo strip) cannot pick the panel.
            last = self.last.crop((x0, 0, x1, self.last.height)) if x1 - x0 != img.width else self.last
            if x1 - x0 != img.width:
                img = img.crop((x0, 0, x1, img.height))
            last_sig, sig = row_sigs(last), row_sigs(img)
            r = find_shift(last_sig, sig) or fuzzy_shift(last, img)
            if r is None:
                return "lost"
            if r[0] == 0:
                return "same"
            self.span_known = True
            if x1 - x0 != self.w:
                self.x0, self.x1, self.w = x0, x1, x1 - x0
                h0 = self.strips[0].height
                self.strips[0] = self.strips[0].crop((x0, 0, x1, h0))
                self.last, self.last_sig = last, last_sig
        else:
            if self.x1 - self.x0 != img.width:
                img = img.crop((self.x0, 0, self.x1, img.height))
            sig = row_sigs(img)
            r = find_shift(self.last_sig, sig) or fuzzy_shift(self.last, img)
            if r is None:
                return "lost"
        d, lo, hi = r
        if d == 0:
            return "same"
        if not self.matched:          # now we know where the fixed footer starts
            self.matched = True
            self.strips[0] = self.strips[0].crop((0, 0, self.w, hi))
            self.done = self.height = hi
        start = max(lo, self.done - d)
        # Rows lo..start of this frame are already in the result (from the last frame). Put the seam in
        # the middle of that overlap rather than at its edge: the rows right next to a fixed header or
        # footer are often darkened by its shadow or a fade, which left thin dark lines at every seam.
        a = max(lo, self.top - d)
        if hi > start and start - a >= 2:
            seam = (a + start) // 2
            cut = min(start - seam, self.strips[-1].height - 1)
            if cut > 0:
                last = self.strips[-1]
                self.strips[-1] = last.crop((0, 0, self.w, last.height - cut))
                self.height -= cut
                start -= cut
        end = max(hi, start)
        if end > start:
            self.strips.append(img.crop((0, start, self.w, end)))
            self.height += end - start
            self.top = start
        else:
            self.top -= d
        self.done = end
        self.last, self.last_sig = img, sig
        return "full" if self.height >= self.max_h else "added"

    def behind(self, img):
        """True if img shows content from above the last frame (the region was scrolled back too far)."""
        if self.x1 - self.x0 != img.width:
            img = img.crop((self.x0, 0, self.x1, img.height))
        r = find_shift(row_sigs(img), self.last_sig) or fuzzy_shift(img, self.last)
        return bool(r and r[0] > 0)

    def result(self):
        parts = list(self.strips)
        if self.matched and self.done < self.last.height:
            parts.append(self.last.crop((0, self.done, self.w, self.last.height)))
        h = sum(p.height for p in parts)
        out = Image.new("RGB", (self.w, h))
        y = 0
        for p in parts:
            out.paste(p, (0, y))
            y += p.height
        return out


class ScrollCapture:
    """Grabs a region repeatedly while it scrolls (auto-scroll or by hand) and stitches the frames.

    A frame is stitched only once the screen has settled (two grabs in a row are the same), so a smooth
    scroll animation or a grid that paints its new rows a moment after it moved never ends up in the
    result. When auto-scroll loses track (the content jumped further than one screen, as some grids do
    for each wheel notch), it scrolls back and carries on with smaller wheel steps."""

    SETTLE_TRIES = 8         # grabs to wait for the screen to stop changing before stitching anyway
    MIN_NOTCH = 0.25         # smallest wheel step auto-scroll falls back to
    MAX_LOST = 8             # auto-scroll gives up (by hand) after this many back-ups in a row

    def __init__(self, master, box, on_done, auto=True):
        self.master, self.box, self.on_done = master, box, on_done
        self.auto, self.gen, self.closed = auto, 0, False
        self.same = 0
        self.moved = False      # True once the content has scrolled at least once
        self.stitch = None
        self.notches = max(1, min(5, (box[3] - box[1]) // 260))   # wheel notches per auto step
        self.sent = 0           # notches sent by the last auto step (to scroll back after a jump)
        self.lost = 0           # back-ups in a row
        self.prev = None        # bytes of the last grab, to see whether the screen has settled
        self.unsettled = self.calm = 0
        self.frame = RegionFrame(master, box, ACCENT)
        self.bar = FloatBar(master, box, [("auto", "", self.toggle_auto), ("done", "✓  " + tr("Done"), self.finish),
                                          ("cancel", "✕  " + tr("Cancel"), self.cancel)])
        self._auto_label()
        self.bar.set(tr("Starting…"))
        esc_pressed()
        master.after(300, self._start)

    def _auto_label(self):
        self.bar.buttons["auto"].configure(text=("⏸  " + tr("Pause")) if self.auto else ("▶  " + tr("Auto-scroll")))

    def _start(self):
        if self.closed:
            return
        try:
            first = grab_box(self.box)
            self.stitch = Stitcher(first)
            self._debug(first, "first")
        except Exception as ex:
            self._close()
            self.on_done(None, str(ex))
            return
        if self.auto:
            cursor_into(self.box)     # after the drag the pointer sits on the region's edge, outside it
        self._loop()

    def toggle_auto(self):
        self.auto = not self.auto
        self.same = 0
        self.lost = 0
        self._auto_label()
        if self.auto:
            cursor_into(self.box)     # the pointer is on the Auto-scroll button, outside the region
        self._loop()

    def _loop(self):
        self.gen += 1
        g = self.gen
        self.prev, self.unsettled, self.calm = None, 0, 0
        if self.auto:
            self.sent = self.notches
            send_wheel(self.box, self.notches)
            self.master.after(380, lambda: self._step(g))
        else:
            self.master.after(150, lambda: self._step(g))

    def _wait(self):
        """Grab again shortly, without scrolling: the screen is still moving or painting."""
        g = self.gen
        self.master.after(120 if self.auto else 150, lambda: self._step(g))

    def _back_up(self):
        """Auto-scroll jumped past the last frame: scroll back and continue with smaller steps."""
        self.lost += 1
        if self.lost > self.MAX_LOST:
            self.auto = False
            self.lost = 0
            self._auto_label()
            self.bar.set(tr("⚠ Lost track – scroll back up a little, then more slowly"))
            self._loop()
            return
        self.bar.set(tr("Scrolling more slowly…"))
        self._debug(None, f"back_up by {self.sent} notches")
        if self.sent:
            send_wheel(self.box, -self.sent)
        self.notches = max(self.MIN_NOTCH, 1 if self.notches > 1 else self.notches / 2)
        self.gen += 1
        g = self.gen
        self.prev, self.unsettled, self.calm, self.sent = None, 0, 0, 0
        self.master.after(500, lambda: self._step(g))

    def _step(self, g):
        if self.closed or g != self.gen:
            return
        if esc_pressed():
            self.finish()
            return
        try:
            img = grab_box(self.box)
        except Exception:
            img = None
        tries, need = (self.SETTLE_TRIES, 2) if self.auto else (2, 1)   # by hand: keep up with the user
        if img is not None and self.unsettled < tries:
            # Auto-scroll stitches only a frame that has stayed the same over two short waits (a quarter second).
            # Up to SETTLE_TRIES changing grabs, then stitch anyway (a video or an animation never settles).
            data = img.tobytes()
            if data == self.prev:
                self.calm += 1
            else:
                if self.prev is not None:
                    self.unsettled += 1
                self.prev, self.calm = data, 0
            if self.calm < need:
                self._wait()
                return
        try:
            r = self.stitch.add(img)
        except Exception:
            r = "lost"
        self._debug(img, r)
        h = self.stitch.height
        if r == "full":
            self.finish()
            return
        if r == "lost":
            if self.auto:
                behind = False
                try:      # only after a back-up: a grid that stopped at its end scrolls back up too far
                    behind = self.lost > 0 and img is not None and self.stitch.behind(img)
                except Exception:
                    pass
                if behind:                        # scrolled back too far: just go on down
                    self._loop()
                    return
                self._back_up()
                return
            self.bar.set(tr("⚠ Lost track – scroll back up a little, then more slowly"))
        elif r == "same":
            if self.sent == 0 and self.auto:      # just scrolled back: this frame is where we were
                self._loop()
                return
            self.same += 1
            if self.auto and self.same >= 3:
                if self.moved:                    # nothing moves any more: end of the page
                    self.finish()
                    return
                self.auto = False                 # it never moved: this window does not take the wheel
                self.same = 0
                self._auto_label()
                self.bar.set(tr("This window does not scroll by itself - scroll down by hand, then Done or Esc"))
                self._loop()
                return
            self.bar.set(tr("{h} px  ·  scroll down (by hand or Auto-scroll)  ·  Esc = done", h=h))
        else:
            self.same = 0
            self.lost = 0
            self.moved = True
            self.bar.set(tr("{h} px  ·  scroll down (by hand or Auto-scroll)  ·  Esc = done", h=h))
        self._loop()

    def _debug(self, img, r):
        """With the MULTICAPTURE_SCROLL_DEBUG environment variable set to a folder, saves every frame
        that was stitched (or not) and a log line, to find out why a window loses track."""
        folder = os.environ.get("MULTICAPTURE_SCROLL_DEBUG")
        if not folder:
            return
        try:
            os.makedirs(folder, exist_ok=True)
            self.dbg_n = getattr(self, "dbg_n", 0) + 1
            if img is not None:
                img.save(os.path.join(folder, f"{self.dbg_n:04d}_{r}.png"))
            with open(os.path.join(folder, "log.txt"), "a", encoding="utf-8") as f:
                f.write(f"{self.dbg_n:04d} {time.strftime('%H:%M:%S')} r={r} auto={self.auto} notches={self.notches} "
                        f"sent={self.sent} lost={self.lost} same={self.same} unsettled={self.unsettled} "
                        f"span=({self.stitch.x0},{self.stitch.x1}) height={self.stitch.height} box={self.box}\n")
        except Exception:
            pass

    def _close(self):
        self.closed = True
        self.frame.destroy()
        self.bar.destroy()

    def finish(self):
        if self.closed:
            return
        self._close()
        self.on_done(self.stitch.result() if self.stitch else None, None)

    def cancel(self):
        if self.closed:
            return
        self._close()
        self.on_done(None, None)


# =========================================================================== SCREEN RECORDING (GIF / MP4)
# GIF frames are kept in memory until saved, so GIF recordings are capped. MP4 recordings are
# encoded while recording (VideoRecorder) and have no length limit.
REC_MAX_SECONDS = 60
REC_MAX_SIDE = 1280
REC_PIXEL_BUDGET = 300_000_000   # frames x pixels kept in memory (about 300 MB while saving the GIF)


class Recording:
    def __init__(self, size, fps=10):
        self.size = size
        self.fps = fps
        self.frames = []     # zlib-compressed RGB bytes, consecutive duplicates removed
        self.times = []      # start time of each frame (s)
        self.end = 0.0
        self.limit_hit = False

    def durations(self):
        ts = self.times + [self.end]
        return [max(20, int(round((ts[i + 1] - ts[i]) * 1000))) for i in range(len(self.frames))]

    def images(self):
        for d in self.frames:
            yield Image.frombytes("RGB", self.size, zlib.decompress(d))


def save_gif(rec, path, progress=None):
    n = len(rec.frames)
    durs = rec.durations()
    it = rec.images()
    first = next(it)

    def rest():
        for i, im in enumerate(it, 2):
            if progress:
                progress(int(i * 100 / n))
            yield im
    first.save(path, save_all=True, append_images=rest(), duration=durs, loop=0, optimize=False)


def find_ffmpeg():
    """Path of an ffmpeg program for MP4 export, or None."""
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    for name in ("ffmpeg.exe", "ffmpeg"):
        p = os.path.join(here, name)
        if os.path.isfile(p):
            return p
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.isfile(p):
            return p
    except Exception:
        pass
    return shutil.which("ffmpeg")


FFMPEG_FLAGS = 0x08000000 if IS_WIN else 0      # CREATE_NO_WINDOW
VIDEO_MAX_SIDE = 1920


def video_cmd(ffmpeg, size, fps, path):
    """ffmpeg command that reads raw RGB frames on stdin and writes an H.264 MP4."""
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")
    w, h = size
    return [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]


def _ffmpeg_error(proc, errf, what="ffmpeg"):
    errf.seek(0)
    msg = errf.read().decode("utf-8", "replace").strip()
    return msg.splitlines()[-1] if msg else f"{what} exited with code {proc.returncode}"


# --------------------------------------------------------------------------- audio (MP4 only)
def audio_available():
    """True when the optional PyAudioWPatch package (WASAPI microphone + loopback) can be imported."""
    try:
        import pyaudiowpatch  # noqa: F401
        return True
    except Exception:
        return False


class AudioWriter:
    """Writes 16-bit PCM chunks to a WAV file, keeping it in step with the wall clock.

    Chunks come with their arrival time (seconds since the recording started). The start of the
    file is padded with silence until the first chunk, and, when fill_gaps is set, every pause in
    the data is filled too: Windows sends nothing on the system-sound (loopback) device while no
    sound plays, and without the padding the sound would drift ahead of the picture.
    """

    def __init__(self, path, rate, channels, fill_gaps=False):
        import wave
        self.rate, self.ch, self.fill_gaps = rate, channels, fill_gaps
        self.frame_bytes = 2 * channels
        self.written = 0                       # frames
        self.lock = threading.Lock()
        self.w = wave.open(path, "wb")
        self.w.setnchannels(channels)
        self.w.setsampwidth(2)
        self.w.setframerate(rate)

    def _silence(self, frames):
        while frames > 0:
            n = min(frames, self.rate)
            self.w.writeframesraw(b"\0" * (n * self.frame_bytes))
            self.written += n
            frames -= n

    def add(self, data, t):
        n = len(data) // self.frame_bytes
        with self.lock:
            if self.w is None:
                return
            gap = int(t * self.rate) - n - self.written
            if gap > self.rate // 20 and (self.fill_gaps or self.written == 0):
                self._silence(gap)
            self.w.writeframesraw(data[:n * self.frame_bytes])
            self.written += n

    def close(self, end):
        with self.lock:
            if self.w is None:
                return
            self._silence(int(end * self.rate) - self.written)
            self.w.close()
            self.w = None


class AudioTrack:
    """Records the default microphone ("mic") or what the speakers play ("system") to a WAV file."""

    def __init__(self, kind, path, t0):
        import pyaudiowpatch as pa
        self.t0 = t0
        self.p = pa.PyAudio()
        try:
            if kind == "mic":
                dev = self.p.get_default_wasapi_device(d_in=True)
            else:
                dev = self.p.get_default_wasapi_loopback()
            rate = int(dev["defaultSampleRate"])
            ch = max(1, int(dev["maxInputChannels"]))
            self.writer = AudioWriter(path, rate, ch, fill_gaps=(kind != "mic"))

            def cb(data, frames, info, status):
                self.writer.add(data, time.perf_counter() - self.t0)
                return (None, pa.paContinue)
            self.stream = self.p.open(format=pa.paInt16, channels=ch, rate=rate, input=True,
                                      input_device_index=dev["index"], frames_per_buffer=rate // 50,
                                      stream_callback=cb)
            self.stream.start_stream()
        except Exception:
            self.p.terminate()
            raise
        self.path = path

    def stop(self, end):
        try:
            self.stream.stop_stream()
            self.stream.close()
        except Exception:
            pass
        self.p.terminate()
        self.writer.close(end)


# --------------------------------------------------------------------------- MP4 result
class VideoTake:
    """A finished MP4 recording: a temporary video file plus optional WAV tracks to mix in."""

    def __init__(self, folder, video, audio, duration, notes):
        self.folder, self.video, self.audio = folder, video, audio
        self.duration, self.notes = duration, notes
        self.limit_hit = False

    def discard(self):
        shutil.rmtree(self.folder, ignore_errors=True)


def save_video(take, path, ffmpeg=None):
    """Moves the recorded video to path, mixing the sound tracks in (AAC) when there are any."""
    try:
        if not take.audio:
            if os.path.exists(path):
                os.remove(path)
            shutil.move(take.video, path)
            return
        ffmpeg = ffmpeg or find_ffmpeg()
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", take.video]
        for a in take.audio:
            cmd += ["-i", a]
        if len(take.audio) == 1:
            cmd += ["-map", "0:v", "-map", "1:a"]
        else:
            ins = "".join(f"[{i + 1}:a]" for i in range(len(take.audio)))
            cmd += ["-filter_complex", f"{ins}amix=inputs={len(take.audio)}:duration=longest:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]"]
        cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                "-t", f"{take.duration:.3f}", "-movflags", "+faststart", path]
        with tempfile.TemporaryFile() as errf:
            proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errf,
                                  creationflags=FFMPEG_FLAGS)
            if proc.returncode != 0:
                raise RuntimeError(_ffmpeg_error(proc, errf))
    finally:
        take.discard()


class _RecorderUI:
    """Red frame + control bar shared by the GIF and MP4 recorders."""

    def _setup_ui(self, master, box, on_done, k):
        self.master, self.box, self.on_done, self.k = master, box, on_done, k
        self.stop_ev = threading.Event()
        self.closed = False
        self.frame = RegionFrame(master, box, REC_RED)
        self.bar = FloatBar(master, box, [("stop", "■  " + tr("Stop"), self.stop),
                                          ("cancel", "✕  " + tr("Cancel"), self.cancel)], dot=REC_RED)
        self.bar.set("0:00")
        esc_pressed()

    def _tick(self):
        if self.closed:
            return
        if esc_pressed():
            self.stop()
            return
        if not self.th.is_alive():          # length / memory limit reached, or an error
            self.stop()
            return
        s = int(time.perf_counter() - self.t0)
        txt = f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"
        self.bar.set(txt + "  ·  " + tr("Esc or Stop to finish"))
        self.master.after(250, self._tick)

    def _grab(self, size, scale):
        try:
            im = grab_box(self.box)
        except Exception:
            return None
        if im is None:
            return None
        l, t = self.box[0], self.box[1]
        cur = cursor_pos()
        if cur and l <= cur[0] < self.box[2] and t <= cur[1] < self.box[3]:
            draw_cursor(im, cur[0] - l, cur[1] - t, self.k)
        if scale < 1:
            im = im.resize(size, Image.BILINEAR)
        return im

    def stop(self):
        self._finish(False)

    def cancel(self):
        self._finish(True)


class GifRecorder(_RecorderUI):
    def __init__(self, master, box, on_done, fps=10, k=1.0):
        self._setup_ui(master, box, on_done, k)
        self.fps = max(1, min(30, int(fps)))
        l, t, r, b = box
        w, h = r - l, b - t
        self.scale = min(1.0, REC_MAX_SIDE / max(w, h))
        self.rec = Recording((max(1, int(w * self.scale)), max(1, int(h * self.scale))), self.fps)
        self.t0 = time.perf_counter()
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()
        self._tick()

    def _run(self):
        rec = self.rec
        interval = 1.0 / self.fps
        nxt = time.perf_counter()
        last = None
        px = rec.size[0] * rec.size[1]
        while not self.stop_ev.is_set():
            now = time.perf_counter()
            if now - self.t0 > REC_MAX_SECONDS or (len(rec.frames) + 1) * px > REC_PIXEL_BUDGET:
                rec.limit_hit = True
                break
            im = self._grab(rec.size, self.scale)
            if im is not None:
                data = zlib.compress(im.tobytes(), 1)
                if data != last:
                    rec.frames.append(data)
                    rec.times.append(now - self.t0)
                    last = data
            nxt += interval
            time.sleep(max(0.0, nxt - time.perf_counter()))
        rec.end = time.perf_counter() - self.t0

    def _finish(self, cancelled):
        if self.closed:
            return
        self.closed = True
        self.stop_ev.set()
        self.th.join(timeout=3)
        self.frame.destroy()
        self.bar.destroy()
        self.on_done(None if cancelled or not self.rec.frames else self.rec)


class VideoRecorder(_RecorderUI):
    """Records straight into an H.264 MP4 file while recording, so there is no length limit and
    memory use stays flat. Optional sound: microphone and/or system sound (see AudioTrack)."""

    def __init__(self, master, box, on_done, fps=10, k=1.0, ffmpeg=None, mic=False, system=False):
        self.fps = max(1, min(30, int(fps)))
        l, t, r, b = box
        w, h = r - l, b - t
        self.scale = min(1.0, VIDEO_MAX_SIDE / max(w, h))
        self.size = (max(1, int(w * self.scale)), max(1, int(h * self.scale)))
        self.folder = tempfile.mkdtemp(prefix="MultiCapture_rec_")
        self.video = os.path.join(self.folder, "video.mp4")
        self.errf = tempfile.TemporaryFile()
        try:
            self.proc = subprocess.Popen(video_cmd(ffmpeg or find_ffmpeg(), self.size, self.fps, self.video),
                                         stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.errf,
                                         creationflags=FFMPEG_FLAGS)
        except Exception:
            self.errf.close()
            shutil.rmtree(self.folder, ignore_errors=True)
            raise
        self._setup_ui(master, box, on_done, k)
        self.error = None
        self.notes = []
        self.frames = 0
        self.t0 = time.perf_counter()
        self.tracks = []
        for kind, on, label in (("mic", mic, tr("microphone")), ("system", system, tr("system sound"))):
            if on:
                try:
                    self.tracks.append(AudioTrack(kind, os.path.join(self.folder, kind + ".wav"), self.t0))
                except Exception:
                    self.notes.append(tr("no {what} recorded (device not available)", what=label))
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()
        self._tick()

    def _run(self):
        interval = 1.0 / self.fps
        nxt = time.perf_counter()
        raw = None
        try:
            while not self.stop_ev.is_set():
                im = self._grab(self.size, self.scale)
                if im is not None:
                    raw = im.tobytes()
                if raw is not None:
                    # one frame per 1/fps of wall-clock time, so the video keeps pace with the sound
                    target = int((time.perf_counter() - self.t0) * self.fps) + 1
                    while self.frames < target:
                        self.proc.stdin.write(raw)
                        self.frames += 1
                nxt = max(nxt + interval, time.perf_counter() - interval)
                time.sleep(max(0.0, nxt - time.perf_counter()))
        except (BrokenPipeError, OSError) as ex:
            self.error = str(ex)

    def _finish(self, cancelled):
        """Ends the recording without holding up the window: the last frames, the sound devices and the end of
        the video file are each waited for in small steps, then on_done gets the result."""
        if self.closed:
            return
        self.closed = True
        self.stop_ev.set()
        self.frame.destroy()
        self.bar.set(tr("Finishing the recording…"))
        self._stop_t = time.perf_counter()
        self._wait_frames(cancelled)

    def _wait_frames(self, cancelled):
        if self.th.is_alive():
            if time.perf_counter() - self._stop_t > 5:      # ffmpeg takes no more frames: end it
                self.proc.kill()
            self.master.after(30, lambda: self._wait_frames(cancelled))
            return
        duration = self.frames / self.fps
        for t in self.tracks:               # in the thread that opened the sound devices
            t.stop(duration)

        def close():
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            try:
                code = self.proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                code = self.proc.wait() or 1
            if code != 0 and not self.error:
                self.error = _ffmpeg_error(self.proc, self.errf)
            self.errf.close()
            self.code = code
        self.th = threading.Thread(target=close, daemon=True)
        self.th.start()
        self._wait_file(cancelled, duration)

    def _wait_file(self, cancelled, duration):
        if self.th.is_alive():
            self.master.after(30, lambda: self._wait_file(cancelled, duration))
            return
        self.bar.destroy()
        if cancelled or self.frames == 0:
            shutil.rmtree(self.folder, ignore_errors=True)
            self.on_done(None)
            return
        take = VideoTake(self.folder, self.video, [t.path for t in self.tracks], duration, self.notes)
        take.error = self.error if self.code != 0 else None
        self.on_done(take)
