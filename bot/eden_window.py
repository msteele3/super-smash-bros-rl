"""Read the isolated Eden client area, normalized to the singles menu calibration."""

import ctypes as c
from contextlib import ExitStack
from ctypes import wintypes as w
from struct import pack

WIDTH, HEIGHT = 853, 533
user, gdi = c.windll.user32, c.windll.gdi32


def api(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = result, args
    return fn


dc_create = api(gdi, "CreateCompatibleDC", w.HDC, w.HDC)
bitmap_create = api(gdi, "CreateCompatibleBitmap", w.HANDLE, w.HDC, c.c_int, c.c_int)
select = api(gdi, "SelectObject", w.HANDLE, w.HDC, w.HANDLE)
free_dc = api(gdi, "DeleteDC", w.BOOL, w.HDC)
free_bitmap = api(gdi, "DeleteObject", w.BOOL, w.HANDLE)
window_dc = api(user, "GetDC", w.HDC, w.HWND)
release_dc = api(user, "ReleaseDC", c.c_int, w.HWND, w.HDC)
capture = api(user, "PrintWindow", w.BOOL, w.HWND, w.HDC, w.UINT)
copy_scaled = api(
    gdi,
    "StretchBlt",
    w.BOOL,
    w.HDC,
    c.c_int,
    c.c_int,
    c.c_int,
    c.c_int,
    w.HDC,
    c.c_int,
    c.c_int,
    c.c_int,
    c.c_int,
    w.DWORD,
)
get_bits = api(
    gdi,
    "GetDIBits",
    c.c_int,
    w.HDC,
    w.HANDLE,
    w.UINT,
    w.UINT,
    c.c_void_p,
    c.c_void_p,
    w.UINT,
)
set_mode = api(gdi, "SetStretchBltMode", c.c_int, w.HDC, c.c_int)


class MenuScreen:
    def __init__(self, pid):
        found = []

        @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def visit(hwnd, _):
            owner = w.DWORD()
            user.GetWindowThreadProcessId(hwnd, c.byref(owner))
            if owner.value == pid and user.IsWindowVisible(hwnd):
                title = c.create_unicode_buffer(512)
                user.GetWindowTextW(hwnd, title, len(title))
                if (
                    title.value.startswith("Eden |")
                    and "Super Smash Bros. Ultimate" in title.value
                    and " | 1.0.0 |" in title.value
                ):
                    found.append(hwnd)
            return True

        user.EnumWindows(visit, 0)
        if len(found) != 1:
            raise RuntimeError(
                "Expected one visible Eden window running Ultimate 1.0.0"
            )
        self.window = found[0]

    def read(self):
        # Per-monitor awareness applies only to this calling thread.
        set_dpi = api(user, "SetThreadDpiAwarenessContext", w.HANDLE, w.HANDLE)
        with ExitStack() as clean:
            previous = set_dpi(-4)
            if previous:
                clean.callback(set_dpi, previous)
            rect = w.RECT()
            if (
                not user.GetClientRect(self.window, c.byref(rect))
                or rect.right <= 0
                or rect.bottom <= 0
            ):
                raise RuntimeError("Eden client area is unavailable")
            source = window_dc(self.window)
            clean.callback(release_dc, self.window, source)

            def surface(width, height):
                dc = dc_create(source)
                clean.callback(free_dc, dc)
                bitmap = bitmap_create(source, width, height)
                clean.callback(free_bitmap, bitmap)
                old = select(dc, bitmap)
                clean.callback(select, dc, old)
                return dc, bitmap, old

            full, _, _ = surface(rect.right, rect.bottom)
            small, bitmap, old = surface(WIDTH, HEIGHT)
            set_mode(small, 4)
            if not capture(self.window, full, 3) or not copy_scaled(
                small,
                0,
                0,
                WIDTH,
                HEIGHT,
                full,
                0,
                0,
                rect.right,
                rect.bottom,
                0xCC0020,
            ):
                raise RuntimeError("Eden menu capture failed")
            select(small, old)
            data = c.create_string_buffer(WIDTH * HEIGHT * 4)
            header = pack(
                "<IiiHHIIiiII", 40, WIDTH, -HEIGHT, 1, 32, 0, len(data), 0, 0, 0, 0
            )
            if get_bits(source, bitmap, 0, HEIGHT, data, header, 0) != HEIGHT:
                raise RuntimeError("Could not read Eden menu pixels")
            return data.raw
