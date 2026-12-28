# -*- coding: utf-8 -*-
"""Only one running MultiCapture per data folder.

The first copy owns a named mutex for as long as it runs. A copy started later asks the first one to come to
the front (a named event), waits for its answer and exits. While the first copy is closing it does not answer,
so the new copy waits for the mutex and then starts normally."""
import ctypes
import hashlib
import os
import threading
import time

WAIT_OBJECT_0, WAIT_ABANDONED_0 = 0x0, 0x80
ERROR_ACCESS_DENIED = 5
SW_RESTORE = 9
WS_MAXIMIZEBOX, GWL_STYLE = 0x10000, -16
SWP_REFRESH = 0x1 | 0x2 | 0x4 | 0x10 | 0x20      # no size, no move, no z-order, no activate, frame changed


def lock_name(folder):
    """Same data folder = same name; the Store version and a test build with other data may run side by side."""
    p = os.path.normcase(os.path.abspath(folder))
    return "Local\\MultiCapture-" + hashlib.sha1(p.encode("utf-8", "replace")).hexdigest()[:16]


class SingleInstance:
    def __init__(self, folder):
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        h, n, b, s = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p
        for name, res, args in (("CreateMutexW", h, (h, b, s)), ("CreateEventW", h, (h, b, b, s)),
                                ("SetEvent", b, (h,)), ("ResetEvent", b, (h,)), ("ReleaseMutex", b, (h,)),
                                ("WaitForSingleObject", n, (h, n)),
                                ("WaitForMultipleObjects", n, (n, ctypes.POINTER(h), b, n))):
            f = getattr(k, name)
            f.restype, f.argtypes = res, args
        name = lock_name(folder)
        self.mutex = k.CreateMutexW(None, False, name)
        self.denied = not self.mutex and ctypes.get_last_error() == ERROR_ACCESS_DENIED
        self.show = k.CreateEventW(None, False, False, name + "-show")      # "come to the front"
        self.ack = k.CreateEventW(None, False, False, name + "-ack")        # "done, you can exit"
        self.owner = False

    def acquire(self, timeout=60.0):
        """True: this is the only copy, go on. False: another copy is running and was asked to show itself."""
        if self.denied:            # the other copy runs as administrator
            return False
        if not (self.mutex and self.show and self.ack):
            return True            # never keep the app from starting because of this check
        if self.k.WaitForSingleObject(self.mutex, 0) in (WAIT_OBJECT_0, WAIT_ABANDONED_0):
            return self._own()
        try:                       # this process was just started by the user: hand on the right to the foreground
            ctypes.windll.user32.AllowSetForegroundWindow(ctypes.c_uint32(0xFFFFFFFF))
        except Exception:
            pass
        self.k.ResetEvent(self.ack)
        both = (ctypes.c_void_p * 2)(self.mutex, self.ack)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.k.SetEvent(self.show)
            r = self.k.WaitForMultipleObjects(2, both, False, 500)
            if r in (WAIT_OBJECT_0, WAIT_ABANDONED_0):
                return self._own()
            if r == WAIT_OBJECT_0 + 1:
                return False
        return False

    def _own(self):
        self.owner = True
        self.k.ResetEvent(self.show)
        return True

    def listen(self, on_show, ready=lambda: True):
        """Calls on_show() (in a thread) whenever another copy is started. No answer while ready() is False."""
        def loop():
            while self.k.WaitForSingleObject(self.show, 0xFFFFFFFF) == WAIT_OBJECT_0:
                if self.owner and ready():
                    on_show()
                    self.k.SetEvent(self.ack)
        if self.owner:
            threading.Thread(target=loop, daemon=True).start()

    def release(self):
        """Call in the thread that called acquire(). The next copy can start from here on."""
        if self.owner:
            self.owner = False
            self.k.ReleaseMutex(self.mutex)


def _hwnd(win):
    return ctypes.c_void_p(int(win.wm_frame(), 16))


def bring_to_front(root):
    """Shows a Tk main window above all others, restored if it was minimized (maximized again if it was)."""
    u, hwnd = ctypes.windll.user32, _hwnd(root)
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, SW_RESTORE)
    # Windows may refuse the foreground to a background program; the z-order can always be changed
    root.attributes("-topmost", True)
    root.attributes("-topmost", False)
    root.lift()
    u.GetLastActivePopup.restype = ctypes.c_void_p
    pop = u.GetLastActivePopup(hwnd)
    if pop and pop != hwnd.value:          # an open dialog gets the keyboard, not the window behind it
        u.SetForegroundWindow(ctypes.c_void_p(pop))
    else:
        root.focus_force()


def add_maximize_box(win):
    """Windows opened with transient() have no taskbar button, but lose their maximize button too."""
    try:
        u, hwnd = ctypes.windll.user32, _hwnd(win)
        st = u.GetWindowLongW(hwnd, GWL_STYLE)
        if not st & WS_MAXIMIZEBOX:
            u.SetWindowLongW(hwnd, GWL_STYLE, st | WS_MAXIMIZEBOX)
            u.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_REFRESH)
    except Exception as ex:
        print("maximize box", ex)
