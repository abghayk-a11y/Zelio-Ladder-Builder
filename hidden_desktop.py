"""Run a Windows GUI app on an isolated "hidden desktop" — a real Win32
desktop object (`CreateDesktop`) inside the same window station, with its
own input queue and its own virtual screen surface. A process launched on
it never renders to the visible screen and never receives (or steals)
input from the physical mouse/keyboard; conversely, input we inject while
associated with that desktop never touches whatever the user is doing on
their own visible desktop. This is the same underlying Win32 mechanism
"Hidden VNC" tools use (see MalwareTech/HiddenDesktop on GitHub for a
reference implementation) — the API itself is a completely ordinary,
documented Windows feature; nothing here hides anything from the user
running it or exfiltrates anything anywhere, it just gives an automated
app its own non-visible surface to run on instead of sharing the real one.

pywin32 doesn't wrap CreateDesktop/SetThreadDesktop/CreateProcess's
lpDesktop field at all, so this talks to user32/kernel32 directly via
ctypes.

Threading model: a Win32 desktop is associated with a THREAD, not a
process — and a thread can only switch which desktop it's associated with
before it has created any window/hook on its current one. So every actual
Win32 call in a session (SetThreadDesktop, CreateProcess, input injection,
screen capture) runs on one dedicated worker thread that does nothing else,
via a simple call queue — never call this module's internals directly from
an arbitrary thread (e.g. an asyncio event loop thread), always go through
HiddenDesktopSession's queued methods.
"""
from __future__ import annotations

import ctypes
import queue
import threading
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any, Callable, Optional

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
gdi32 = ctypes.windll.gdi32

GENERIC_ALL = 0x10000000
DESKTOP_SWITCHDESKTOP = 0x0100  # not used (we deliberately never switch the visible desktop)
CREATE_NEW_CONSOLE = 0x00000010
NORMAL_PRIORITY_CLASS = 0x00000020
SW_SHOWNORMAL = 1
SW_SHOW = 5

SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD),
        ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD),
        ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p
]
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
kernel32.CreateProcessW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
    wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
    ctypes.POINTER(STARTUPINFOW), ctypes.POINTER(PROCESS_INFORMATION),
]
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetDesktopWindow.restype = wintypes.HWND
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetMenuStringW.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.LPWSTR, ctypes.c_int, wintypes.UINT]
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]


def _check(ok, fn_name: str):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error(), f"{fn_name} failed")


class HiddenDesktopSession:
    """One hidden desktop plus one dedicated worker thread pinned to it.
    Create one instance per app you want isolated; call `.close()` when
    done (or use as a context manager) to tear down the desktop and kill
    the child process."""

    def __init__(self, name: Optional[str] = None):
        self.name = name or f"HiddenDesktop_{id(self):x}"
        self._hdesk: Optional[int] = None
        self._proc_info: Optional[PROCESS_INFORMATION] = None
        self._q: "queue.Queue[tuple[Callable, tuple, dict, queue.Queue]]" = queue.Queue()
        self._thread = threading.Thread(target=self._worker_main, daemon=True)
        self._ready = threading.Event()
        self._error: Optional[BaseException] = None
        self._thread.start()
        self._ready.wait(timeout=10)
        if self._error is not None:
            raise self._error

    # --- worker thread: every real Win32 call happens here, and only here ---
    def _worker_main(self) -> None:
        try:
            ctypes.set_last_error(0)
            hdesk = user32.CreateDesktopW(self.name, None, None, 0, GENERIC_ALL, None)
            _check(hdesk, "CreateDesktopW")
            self._hdesk = hdesk
            _check(user32.SetThreadDesktop(hdesk), "SetThreadDesktop")
        except BaseException as exc:  # noqa: BLE001
            self._error = exc
            self._ready.set()
            return
        self._ready.set()

        while True:
            fn, args, kwargs, result_q = self._q.get()
            if fn is None:  # sentinel for shutdown
                break
            try:
                result_q.put(("ok", fn(*args, **kwargs)))
            except BaseException as exc:  # noqa: BLE001
                result_q.put(("err", exc))

    def _call(self, fn: Callable, *args, **kwargs) -> Any:
        result_q: "queue.Queue[tuple[str, Any]]" = queue.Queue()
        self._q.put((fn, args, kwargs, result_q))
        status, value = result_q.get()
        if status == "err":
            raise value
        return value

    # --- process launch (runs on the worker thread via _call) --------------
    def _launch(self, command_line: str) -> PROCESS_INFORMATION:
        si = STARTUPINFOW()
        si.cb = ctypes.sizeof(STARTUPINFOW)
        si.lpDesktop = f"WinSta0\\{self.name}"
        si.dwFlags = 0x00000001  # STARTF_USESHOWWINDOW
        si.wShowWindow = SW_SHOWNORMAL
        pi = PROCESS_INFORMATION()
        buf = ctypes.create_unicode_buffer(command_line, max(len(command_line) + 1, 260))
        ok = kernel32.CreateProcessW(
            None, buf, None, None, False, NORMAL_PRIORITY_CLASS, None, None, ctypes.byref(si), ctypes.byref(pi)
        )
        _check(ok, "CreateProcessW")
        return pi

    def launch(self, command_line: str, wait: float = 2.0) -> dict:
        """Start `command_line` (e.g. a full path to an .exe, optionally with
        arguments) on this hidden desktop. Returns {"pid": ..., "tid": ...}.
        The process is invisible on the real screen from the moment it
        starts — there is no flash of a window appearing and disappearing."""
        pi = self._call(self._launch, command_line)
        self._proc_info = pi
        time.sleep(wait)
        return {"pid": pi.dwProcessId, "tid": pi.dwThreadId}

    # --- input injection (runs on the worker thread) ------------------------
    #
    # IMPORTANT, discovered the hard way: SendInput (the normal way pyautogui
    # etc. inject input) ONLY works for whatever desktop is the current
    # "input desktop" — the one actually receiving real hardware input. It
    # silently fails (returns 0, GetLastError()==0, no exception-worthy error
    # code at all) for a hidden/non-displayed desktop, full stop, no
    # workaround. This is *why* real HVNC tools don't use SendInput: they
    # PostMessage/SendMessage window messages (WM_LBUTTONDOWN, WM_CHAR, ...)
    # directly to a specific HWND instead — that path doesn't care which
    # desktop is visible, it just needs a valid window handle, which we have
    # because we own the process we launched. Every input method below uses
    # PostMessage, never SendInput.
    #
    # Trade-off versus SendInput/pyautogui: PostMessage delivers a message to
    # exactly the HWND you name — it does NOT hit-test through child windows
    # the way real hardware input does. This works great for a single
    # owner-drawn surface that does its own hit-testing in its WndProc
    # (ZelioSoft2's ladder grid and DIG panels are exactly that, per
    # HANDOFF.md — "the grid is custom-drawn, not native Windows controls").
    # It does NOT automatically route into an arbitrary nested native child
    # control the way a real click would — find that specific child HWND
    # first (see find_child_window) and message it directly.

    def find_windows_for_pid(self, pid: int) -> list[int]:
        """Every top-level HWND belonging to `pid`, on THIS session's hidden
        desktop (EnumWindows only sees the calling thread's own desktop, and
        every call here runs on the worker thread already pinned to it)."""
        import win32gui as _wg
        import win32process as _wp

        found = []

        def _cb(hwnd, _):
            _, found_pid = _wp.GetWindowThreadProcessId(hwnd)
            if found_pid == pid:
                found.append(hwnd)
            return True

        def _do():
            _wg.EnumWindows(_cb, None)
            return found
        return self._call(_do)

    def find_child_window(self, parent_hwnd: int, class_name: Optional[str] = None, title: Optional[str] = None) -> Optional[int]:
        """First child of `parent_hwnd` matching `class_name` and/or `title`
        (case-insensitive substring). E.g. Notepad's text area is class
        "Edit"."""
        import win32gui as _wg

        found = [None]

        def _cb(hwnd, _):
            if found[0] is not None:
                return True
            cls = _wg.GetClassName(hwnd)
            txt = _wg.GetWindowText(hwnd)
            if class_name and class_name.lower() not in cls.lower():
                return True
            if title and title.lower() not in txt.lower():
                return True
            found[0] = hwnd
            return True

        def _do():
            _wg.EnumChildWindows(parent_hwnd, _cb, None)
            return found[0]
        return self._call(_do)

    def list_children(self, hwnd: int) -> list[dict]:
        """Every immediate child of `hwnd` with its class name and rect
        relative to `hwnd`'s own client area, sorted top-to-bottom then
        left-to-right (same convention as zelio_driver.py's LED-panel
        reader, for the same reason: these switches/lamps carry no window
        text at all, only geometry distinguishes them)."""
        import win32gui as _wg

        out = []

        def _cb(child, _):
            l, t, r, b = _wg.GetWindowRect(child)
            pl, pt, _, _ = _wg.GetWindowRect(hwnd)
            out.append({
                "hwnd": child,
                "class": _wg.GetClassName(child),
                "rect": (l - pl, t - pt, r - pl, b - pt),
            })
            return True

        def _do():
            _wg.EnumChildWindows(hwnd, _cb, None)
            return out
        children = self._call(_do)
        children.sort(key=lambda c: (round(c["rect"][1] / 8), c["rect"][0]))
        return children

    def click_window(self, hwnd: int, x: int, y: int, button: str = "left") -> None:
        """Click at (x, y) — CLIENT coordinates of `hwnd`, i.e. relative to
        that window's own top-left content area, same convention
        zelio_driver.py already uses for the real (visible) window. Posts
        directly to `hwnd`; does not hit-test through children (see the
        module-level note above) — target the exact HWND you mean to click."""
        import win32con as _wc
        import win32gui as _wg

        lparam = (y << 16) | (x & 0xFFFF)
        down_msg = _wc.WM_LBUTTONDOWN if button == "left" else _wc.WM_RBUTTONDOWN
        up_msg = _wc.WM_LBUTTONUP if button == "left" else _wc.WM_RBUTTONUP
        wparam = _wc.MK_LBUTTON if button == "left" else _wc.MK_RBUTTON

        def _do():
            _wg.PostMessage(hwnd, _wc.WM_MOUSEMOVE, 0, lparam)
            _wg.PostMessage(hwnd, down_msg, wparam, lparam)
            _wg.PostMessage(hwnd, up_msg, 0, lparam)
        self._call(_do)
        time.sleep(0.1)

    def type_into(self, hwnd: int, text: str) -> None:
        """Type `text` into `hwnd` via WM_CHAR, one message per character —
        works for standard edit controls and most custom-drawn surfaces that
        handle WM_CHAR themselves."""
        import win32con as _wc
        import win32gui as _wg

        def _do():
            for ch in text:
                _wg.PostMessage(hwnd, _wc.WM_CHAR, ord(ch), 0)
        self._call(_do)

    def key_window(self, hwnd: int, vk_code: int) -> None:
        """Press and release a single virtual-key code (win32con.VK_*) on
        `hwnd` via WM_KEYDOWN/WM_KEYUP."""
        import win32con as _wc
        import win32gui as _wg

        def _do():
            _wg.PostMessage(hwnd, _wc.WM_KEYDOWN, vk_code, 0)
            _wg.PostMessage(hwnd, _wc.WM_KEYUP, vk_code, 0xC0000001)
        self._call(_do)

    def click_menu_path(self, hwnd: int, *item_names: str) -> None:
        """Invoke a menu item by walking the window's own menu bar by NAME
        (e.g. click_menu_path(hwnd, "Archivo", "Abrir un programa existente"))
        and posting its command ID directly (WM_COMMAND) — no pixel-clicking
        involved, so it's immune to menu layout ever shifting, and it works
        whether or not the window is visible (menus are a data structure on
        the HWND, not something that needs to be seen to be driven)."""
        import win32con as _wc
        import win32gui as _wg

        def _menu_text(hmenu, index) -> str:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetMenuStringW(hmenu, index, buf, 256, 0x400)  # MF_BYPOSITION
            return buf.value.replace("&", "").strip()

        def _do():
            hmenu = _wg.GetMenu(hwnd)
            if not hmenu:
                raise RuntimeError(f"window {hwnd} has no menu bar")
            current = hmenu
            for depth, name in enumerate(item_names):
                count = _wg.GetMenuItemCount(current)
                match_index = None
                for i in range(count):
                    if _menu_text(current, i).lower() == name.lower():
                        match_index = i
                        break
                if match_index is None:
                    available = [_menu_text(current, i) for i in range(count)]
                    raise ValueError(f"menu item {name!r} not found at depth {depth}; available: {available}")
                is_last = depth == len(item_names) - 1
                if is_last:
                    cmd_id = _wg.GetMenuItemID(current, match_index)
                    if cmd_id == -1:
                        raise ValueError(f"{name!r} is a submenu, not a clickable item")
                    _wg.PostMessage(hwnd, _wc.WM_COMMAND, cmd_id, 0)
                else:
                    sub = _wg.GetSubMenu(current, match_index)
                    if not sub:
                        raise ValueError(f"{name!r} has no submenu (depth {depth})")
                    current = sub
        self._call(_do)
        time.sleep(0.3)

    # --- screen capture (runs on the worker thread) -------------------------
    def _screen_size(self) -> tuple[int, int]:
        SM_CXSCREEN, SM_CYSCREEN = 0, 1
        return user32.GetSystemMetrics(SM_CXSCREEN), user32.GetSystemMetrics(SM_CYSCREEN)

    def _capture(self, hwnd: int):
        """Capture one window's content via PrintWindow (WM_PRINT), not a
        desktop-wide BitBlt. Desktop-wide GetDC+BitBlt against a hidden
        desktop's root window reliably fails here — silently, GetLastError
        0, no documented reason found — so this captures per-window instead,
        which sidesteps that entirely (and is the more robust approach for
        an occluded/invisible window even on a normal desktop)."""
        import win32gui as _wg

        left, top, right, bottom = _wg.GetWindowRect(hwnd)
        w, h = right - left, bottom - top
        ctypes.set_last_error(0)
        hdc_screen = user32.GetDC(hwnd)
        if not hdc_screen:
            raise ctypes.WinError(ctypes.get_last_error(), "GetDC")
        try:
            hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
            if not hdc_mem:
                raise ctypes.WinError(ctypes.get_last_error(), "CreateCompatibleDC")
            try:
                hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
                if not hbmp:
                    raise ctypes.WinError(ctypes.get_last_error(), "CreateCompatibleBitmap")
                try:
                    old = gdi32.SelectObject(hdc_mem, hbmp)
                    PW_RENDERFULLCONTENT = 0x00000002
                    ok = user32.PrintWindow(hwnd, hdc_mem, PW_RENDERFULLCONTENT)
                    if not ok:
                        raise ctypes.WinError(ctypes.get_last_error(), "PrintWindow")
                    gdi32.SelectObject(hdc_mem, old)

                    class BITMAPINFOHEADER(ctypes.Structure):
                        _fields_ = [
                            ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                            ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                            ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                            ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
                        ]

                    bmi = BITMAPINFOHEADER()
                    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                    bmi.biWidth = w
                    bmi.biHeight = -h  # top-down
                    bmi.biPlanes = 1
                    bmi.biBitCount = 32
                    bmi.biCompression = 0  # BI_RGB
                    buf = ctypes.create_string_buffer(w * h * 4)
                    got = gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
                    if not got:
                        raise ctypes.WinError(ctypes.get_last_error(), "GetDIBits")
                    return w, h, bytes(buf)
                finally:
                    gdi32.DeleteObject(hbmp)
            finally:
                gdi32.DeleteDC(hdc_mem)
        finally:
            user32.ReleaseDC(hwnd, hdc_screen)

    def screenshot(self, hwnd: int, save_path: str) -> str:
        """Capture `hwnd`'s content (see _capture — PrintWindow-based, not a
        desktop-wide grab) to a PNG. This is how you 'see' what the isolated
        app is doing without it ever having touched the real display."""
        from PIL import Image

        w, h, raw = self._call(self._capture, hwnd)
        img = Image.frombuffer("RGB", (w, h), raw, "raw", "BGRX", 0, 1)
        img.save(save_path)
        return save_path

    # --- ZelioSoft2-specific helpers (built on the generic mechanism above) --
    # Everything from here down is not a generic hidden-desktop primitive —
    # it's the same automation zelio_driver.py does on the VISIBLE window,
    # reimplemented on top of PostMessage/WM_COMMAND so it works isolated.

    ZELIO_EXE = r"C:\Program Files (x86)\Schneider Electric\Zelio2\ZelioSoft2 V5.4.3\Zelio2.exe"

    def open_zelio(self, file_path: Optional[str] = None, exe_path: Optional[str] = None, wait: float = 3.0) -> int:
        """Launch ZelioSoft2 on this hidden desktop, optionally with a .zm2
        file already loaded (passed as a command-line argument — this loads
        the file directly into the editor, skipping the 'Bienvenido' welcome
        dialog entirely, which would otherwise need its own child-window
        click-mapping to get past). Stores and returns the main frame's
        HWND (self.main_hwnd)."""
        import win32gui as _wg

        exe = exe_path or self.ZELIO_EXE
        cmd = f'"{exe}"' if not file_path else f'"{exe}" "{file_path}"'
        info = self.launch(cmd, wait=wait)
        for hwnd in self.find_windows_for_pid(info["pid"]):
            if "ZelioSoft" in self._call(_wg.GetWindowText, hwnd):
                self.main_hwnd = hwnd
                return hwnd
        raise RuntimeError("ZelioSoft2 launched but its main window wasn't found")

    def enter_simulation(self) -> None:
        """Modo -> Simulación."""
        self.click_menu_path(self.main_hwnd, "Modo", "Simulaci\u00f3n")

    def press_run(self) -> None:
        """Simulación -> Inic y Run. Required before any input toggle has an
        effect and before the DIG panels exist to read."""
        self.click_menu_path(self.main_hwnd, "Simulaci\u00f3n", "Inic y Run")

    def stop_simulation(self) -> None:
        """Simulación -> Stop. Resets every input/output/timer/counter."""
        self.click_menu_path(self.main_hwnd, "Simulaci\u00f3n", "Stop")

    def exit_simulation(self) -> None:
        """Modo -> Edición."""
        self.click_menu_path(self.main_hwnd, "Modo", "Edici\u00f3n")

    def _find_dig_panel(self, title: str) -> int:
        import win32gui as _wg

        for hwnd in self.find_windows_for_pid(self._proc_info.dwProcessId):
            if self._call(_wg.GetWindowText, hwnd) == title:
                return hwnd
        raise RuntimeError(f"'{title}' panel not found — call enter_simulation() and press_run() first")

    def _dig_switches(self, panel_hwnd: int) -> list[dict]:
        """The 6 or 12 actual switch/lamp child controls of a DIG panel, in
        row-major order (I1..I6[,IB..IG] / Q1..Q6[,Q7,Q8]) — see
        list_children's docstring for why geometry, not text, orders these."""
        return [c for c in self.list_children(panel_hwnd) if c["class"] == "AfxWnd140"]

    @staticmethod
    def _names_for_count(prefix: str, count: int) -> list[str]:
        if prefix == "I":
            if count <= 6:
                return [f"I{i}" for i in range(1, count + 1)]
            return [f"I{i}" for i in range(1, 7)] + [f"I{chr(ord('B') + i)}" for i in range(count - 6)]
        if count <= 6:
            return [f"Q{i}" for i in range(1, count + 1)]
        return [f"Q{i}" for i in range(1, 7)] + [f"Q{i}" for i in range(7, count + 1)]

    def force_repaint(self) -> None:
        """Force the floating DIG panels to redraw before they're read.

        They cache a stale bitmap and don't reliably repaint after a state
        change, so a capture taken right after a click returns the *previous*
        value (same ZelioSoft2 bug `zelio_driver.force_repaint` works around on
        the visible window). A restore-then-maximize cycle is what actually
        clears it; PrintWindow alone does not."""
        import win32con
        import win32gui as _wg

        self._call(_wg.ShowWindow, self.main_hwnd, win32con.SW_RESTORE)
        self._call(_wg.ShowWindow, self.main_hwnd, win32con.SW_MAXIMIZE)

    def read_inputs(self) -> dict[str, bool]:
        """Every input switch's current state, e.g. {'I1': False, ...}."""
        self.force_repaint()
        panel = self._find_dig_panel("Entradas DIG")
        switches = self._dig_switches(panel)
        names = self._names_for_count("I", len(switches))
        w, h, raw = self._call(self._capture, panel)
        out = {}
        for name, sw in zip(names, switches):
            l, t, r, b = sw["rect"]
            cx, cy = (l + r) // 2, (t + b) // 2
            idx = (cy * w + cx) * 4
            px = raw[idx:idx + 4]  # BGRX
            out[name] = px[2] > 200  # red channel high -> ON (see zelio_driver.py calibration)
        return out

    def read_outputs(self) -> dict[str, bool]:
        """Every output lamp's current state, e.g. {'Q1': True, ...}."""
        self.force_repaint()
        panel = self._find_dig_panel("Salidas DIG")
        switches = self._dig_switches(panel)
        names = self._names_for_count("Q", len(switches))
        w, h, raw = self._call(self._capture, panel)
        out = {}
        for name, sw in zip(names, switches):
            l, t, r, b = sw["rect"]
            cx, cy = (l + r) // 2, (t + b) // 2
            idx = (cy * w + cx) * 4
            px = raw[idx:idx + 4]  # BGRX
            out[name] = px[0] > 180  # blue channel high -> ON (see zelio_driver.py calibration)
        return out

    def set_input(self, name: str, on: bool, attempts: int = 3) -> None:
        """Toggle input switch `name` (e.g. 'I1', 'IB') to `on`. Idempotent —
        a no-op if it's already in the requested state.

        The click is verified and retried, because a switch that doesn't take
        is indistinguishable from a program that ignored the input: it silently
        turns a passing test into a false negative."""
        panel = self._find_dig_panel("Entradas DIG")
        switches = self._dig_switches(panel)
        names = self._names_for_count("I", len(switches))
        if name not in names:
            raise ValueError(f"{name!r} not found (available: {names})")
        sw = switches[names.index(name)]
        l, t, r, b = sw["rect"]

        for _ in range(attempts):
            if self.read_inputs().get(name) == on:
                return
            self.click_window(sw["hwnd"], (r - l) // 2, (b - t) // 2)
            time.sleep(0.2)
        if self.read_inputs().get(name) != on:
            raise RuntimeError(f"{name} would not switch {'ON' if on else 'OFF'} after {attempts} clicks")

    # --- teardown -------------------------------------------------------
    def close(self) -> None:
        if self._proc_info is not None:
            try:
                kernel32.TerminateProcess(self._proc_info.hProcess, 0)
            except Exception:
                pass
        if self._hdesk is not None:
            def _do():
                user32.CloseDesktop(self._hdesk)
            try:
                self._call(_do)
            except Exception:
                pass
        self._q.put((None, (), {}, queue.Queue()))

    def __enter__(self) -> "HiddenDesktopSession":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


if __name__ == "__main__":
    import sys

    if "--debug-win32gui" in sys.argv:
        import win32gui as _wg
        import win32process as _wp
        for name in ("EnumWindows", "PostMessage", "SendMessage", "SetForegroundWindow", "IsWindowVisible", "GetClassName", "EnumChildWindows", "GetMenu", "GetSubMenu", "GetMenuItemID", "GetMenuItemCount", "GetMenuString"):
            print("win32gui." + name, hasattr(_wg, name))
        for name in ("GetWindowThreadProcessId",):
            print("win32process." + name, hasattr(_wp, name))
        raise SystemExit(0)

    if "--debug-structs" in sys.argv:
        print("sizeof(INPUT) =", ctypes.sizeof(INPUT), "(expect 40 on x64)")
        print("sizeof(MOUSEINPUT) =", ctypes.sizeof(MOUSEINPUT), "(expect 32 on x64)")
        print("sizeof(KEYBDINPUT) =", ctypes.sizeof(KEYBDINPUT), "(expect 24 or 32 depending on alignment)")
        print("sizeof(_INPUTUNION) =", ctypes.sizeof(_INPUTUNION))
        print("offsetof(INPUT.u) =", INPUT.u.offset)
        raise SystemExit(0)

    # End-to-end sanity check using the consolidated API: launch ZelioSoft2
    # with a program pre-loaded, run its simulation, toggle inputs, read
    # outputs back — all on a hidden desktop, all through the class's own
    # methods (no ad-hoc window-hunting in this script anymore).
    TEST_FILE = str(Path(__file__).parent / "estacionamiento_8_vehiculos.zm2")
    with HiddenDesktopSession("SanityCheckDesktop") as sess:
        print("opening ZelioSoft2 with", TEST_FILE)
        sess.open_zelio(TEST_FILE)
        print("main hwnd:", sess.main_hwnd)

        sess.enter_simulation()
        sess.press_run()
        time.sleep(0.5)

        print("inputs before:", sess.read_inputs())
        print("outputs before:", sess.read_outputs())

        sess.set_input("I1", True)
        sess.set_input("I2", True)
        time.sleep(0.5)

        print("inputs after:", sess.read_inputs())
        print("outputs after:", sess.read_outputs())

        assert sess.read_outputs()["Q1"] is True, "Q1 should be ON after I1+I2"
        print("OK: Q1 turned on as expected, entirely on a hidden desktop.")
