# -*- coding: utf-8 -*-
"""Printing pictures on Windows with the standard print dialog (printer, copies, paper, orientation).

Pure ctypes / GDI: no extra package, so the .exe and the Store package stay as they are, and nothing
goes through a temp file another program must open (a packaged app's temp folder can be private).
"""
import ctypes
import sys
from ctypes import wintypes

from PIL import Image

PD_RETURNDC = 0x100
PD_RETURNDEFAULT = 0x400
PD_NOSELECTION = 0x4
PD_NOPAGENUMS = 0x8
PD_USEDEVMODECOPIESANDCOLLATE = 0x40000
DM_ORIENTATION = 0x1
DMORIENT_PORTRAIT, DMORIENT_LANDSCAPE = 1, 2
HORZRES, VERTRES, LOGPIXELSX, LOGPIXELSY = 8, 10, 88, 90
PHYSICALWIDTH, PHYSICALHEIGHT, PHYSICALOFFSETX, PHYSICALOFFSETY = 110, 111, 112, 113
HALFTONE, DIB_RGB_COLORS, SRCCOPY = 4, 0, 0x00CC0020
# DEVMODEW: dmDeviceName WCHAR[32] (64 bytes), 4 WORDs, dmFields DWORD at 72, dmOrientation short at 76
_DM_FIELDS, _DM_ORIENT = 72, 76

MARGIN_IN = 0.4          # blank border around the picture, counted from the paper edge
SCREEN_DPI = 96          # a screenshot is never printed bigger than it looked on the screen


def available():
    return sys.platform == "win32"


def page_orientation(sizes):
    """Landscape when most of the pictures are wider than tall."""
    wide = sum(1 for w, h in sizes if w > h)
    return DMORIENT_LANDSCAPE if wide * 2 > len(sizes) else DMORIENT_PORTRAIT


def fit_rect(img_w, img_h, area, dpi):
    """Where a picture goes on the page: (x, y, w, h) in device pixels, centred in the printable area
    (x, y, w, h), as large as fits but not larger than its size on a 96-dpi screen."""
    ax, ay, aw, ah = area
    if img_w <= 0 or img_h <= 0 or aw <= 0 or ah <= 0:
        return ax, ay, 0, 0
    s = min(aw / img_w, ah / img_h, dpi / SCREEN_DPI)
    w, h = max(1, round(img_w * s)), max(1, round(img_h * s))
    return ax + (aw - w) // 2, ay + (ah - h) // 2, w, h


def printable_area(horz, vert, phys_w, phys_h, off_x, off_y, dpi_x, dpi_y, margin_in=MARGIN_IN):
    """The part of the page to print on, in the device's coordinates (which start at the printable
    corner, off_x / off_y from the paper edge): the paper minus a margin, cut to what the printer reaches."""
    mx, my = int(dpi_x * margin_in), int(dpi_y * margin_in)
    left, top = max(0, mx - off_x), max(0, my - off_y)
    right = min(horz, phys_w - mx - off_x)
    bottom = min(vert, phys_h - my - off_y)
    if right - left < horz // 3 or bottom - top < vert // 3:   # odd driver values: use what it reaches
        return 0, 0, horz, vert
    return left, top, right - left, bottom - top


def dib_bits(img):
    """24-bit bottom-up BGR rows, each padded to 4 bytes, as StretchDIBits wants them."""
    rgb = img.convert("RGB")
    stride = (rgb.width * 3 + 3) & ~3
    return rgb.tobytes("raw", "BGR", stride, -1), stride


class _PRINTDLGW(ctypes.Structure):
    _fields_ = [("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND), ("hDevMode", wintypes.HGLOBAL),
                ("hDevNames", wintypes.HGLOBAL), ("hDC", wintypes.HDC), ("Flags", wintypes.DWORD),
                ("nFromPage", wintypes.WORD), ("nToPage", wintypes.WORD), ("nMinPage", wintypes.WORD),
                ("nMaxPage", wintypes.WORD), ("nCopies", wintypes.WORD), ("hInstance", wintypes.HINSTANCE),
                ("lCustData", wintypes.LPARAM), ("lpfnPrintHook", ctypes.c_void_p),
                ("lpfnSetupHook", ctypes.c_void_p), ("lpPrintTemplateName", wintypes.LPCWSTR),
                ("lpSetupTemplateName", wintypes.LPCWSTR), ("hPrintTemplate", wintypes.HGLOBAL),
                ("hSetupTemplate", wintypes.HGLOBAL)]
    if ctypes.sizeof(ctypes.c_void_p) == 4:   # commdlg.h packs it to 1 byte on 32-bit Windows only
        _pack_ = 1


class _DOCINFOW(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_int), ("lpszDocName", wintypes.LPCWSTR), ("lpszOutput", wintypes.LPCWSTR),
                ("lpszDatatype", wintypes.LPCWSTR), ("fwType", wintypes.DWORD)]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def _api():
    comdlg = ctypes.WinDLL("comdlg32")
    gdi = ctypes.WinDLL("gdi32")
    k32 = ctypes.WinDLL("kernel32")
    comdlg.PrintDlgW.argtypes = [ctypes.POINTER(_PRINTDLGW)]
    comdlg.PrintDlgW.restype = wintypes.BOOL
    comdlg.CommDlgExtendedError.restype = wintypes.DWORD
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.restype = wintypes.HGLOBAL
    gdi.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
    gdi.StartDocW.argtypes = [wintypes.HDC, ctypes.POINTER(_DOCINFOW)]
    for f in ("StartPage", "EndPage", "EndDoc", "AbortDoc", "DeleteDC"):
        getattr(gdi, f).argtypes = [wintypes.HDC]
    gdi.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
    gdi.SetBrushOrgEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    gdi.StretchDIBits.argtypes = [wintypes.HDC] + [ctypes.c_int] * 8 + [ctypes.c_void_p, ctypes.c_void_p,
                                                                      wintypes.UINT, wintypes.DWORD]
    return comdlg, gdi, k32


def _set_orientation(k32, hdevmode, orient):
    p = k32.GlobalLock(hdevmode)
    if not p:
        return
    try:
        fields = ctypes.c_uint32.from_address(p + _DM_FIELDS)
        fields.value |= DM_ORIENTATION
        ctypes.c_short.from_address(p + _DM_ORIENT).value = orient
    finally:
        k32.GlobalUnlock(hdevmode)


def ask_printer(sizes, owner=0):
    """Shows the Windows print dialog. sizes: of the pictures, to preselect the paper orientation.
    Returns a PrintJob, or None when the user cancelled. Raises OSError on a printer error."""
    if not available():
        raise OSError("Printing is only available on Windows")
    comdlg, gdi, k32 = _api()
    pd = _PRINTDLGW()
    pd.lStructSize = ctypes.sizeof(_PRINTDLGW)
    pd.hwndOwner = owner or None
    pd.Flags = PD_RETURNDEFAULT
    pd.nCopies = 1
    if comdlg.PrintDlgW(ctypes.byref(pd)) and pd.hDevMode:   # the default printer: preset the orientation
        _set_orientation(k32, pd.hDevMode, page_orientation(sizes))
    pd.Flags = PD_RETURNDC | PD_NOSELECTION | PD_NOPAGENUMS | PD_USEDEVMODECOPIESANDCOLLATE
    pd.hDC = None
    try:
        if not comdlg.PrintDlgW(ctypes.byref(pd)):
            err = comdlg.CommDlgExtendedError()
            if err:
                raise OSError(f"Print dialog error 0x{err:X}")
            return None
        if not pd.hDC:
            raise OSError("The printer could not be opened")
        return PrintJob(pd.hDC)
    finally:
        for h in (pd.hDevMode, pd.hDevNames):
            if h:
                k32.GlobalFree(h)


class PrintJob:
    """An opened printer. send() can run in any thread, so a slow printer does not hold up the window."""

    def __init__(self, hdc):
        self.hdc = hdc

    def send(self, images, title, progress=None):
        """Prints each picture on its own page and closes the printer. Returns the number of pages."""
        _, gdi, _ = _api()
        hdc = self.hdc
        try:
            cap = lambda i: gdi.GetDeviceCaps(hdc, i)
            area = printable_area(cap(HORZRES), cap(VERTRES), cap(PHYSICALWIDTH), cap(PHYSICALHEIGHT),
                                  cap(PHYSICALOFFSETX), cap(PHYSICALOFFSETY), cap(LOGPIXELSX), cap(LOGPIXELSY))
            dpi = cap(LOGPIXELSX) or 300
            di = _DOCINFOW(ctypes.sizeof(_DOCINFOW), title, None, None, 0)
            if gdi.StartDocW(hdc, ctypes.byref(di)) <= 0:
                raise OSError("The printer refused the document")
            pages = 0
            try:
                for im in images:
                    if progress:
                        progress(pages + 1)
                    if gdi.StartPage(hdc) <= 0:
                        raise OSError("The printer refused a page")
                    gdi.SetStretchBltMode(hdc, HALFTONE)
                    gdi.SetBrushOrgEx(hdc, 0, 0, None)
                    bits, _ = dib_bits(im)
                    bmi = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), im.width, im.height, 1, 24, 0,
                                            len(bits), 0, 0, 0, 0)
                    x, y, w, h = fit_rect(im.width, im.height, area, dpi)
                    if gdi.StretchDIBits(hdc, x, y, w, h, 0, 0, im.width, im.height, bits, ctypes.byref(bmi),
                                         DIB_RGB_COLORS, SRCCOPY) == 0:
                        raise OSError("The picture could not be sent to the printer")
                    if gdi.EndPage(hdc) <= 0:
                        raise OSError("The printer refused a page")
                    pages += 1
            except Exception:
                gdi.AbortDoc(hdc)
                raise
            gdi.EndDoc(hdc)
            return pages
        finally:
            gdi.DeleteDC(hdc)


def flatten(img):
    """Transparent parts print white."""
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, "#FFFFFF")
        bg.paste(img, mask=img.getchannel("A"))
        return bg
    return img.convert("RGB")
