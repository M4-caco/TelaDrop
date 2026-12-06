"""Per-pixel alpha windows on Windows (UpdateLayeredWindow): real transparency, soft edges and shadows."""
import ctypes
import ctypes.wintypes as wt

WS_EX_LAYERED, WS_EX_NOACTIVATE, GWL_EXSTYLE, ULW_ALPHA = 0x80000, 0x08000000, -20, 2


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [('op', ctypes.c_byte), ('flags', ctypes.c_byte), ('alpha', ctypes.c_ubyte), ('format', ctypes.c_byte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('size', wt.DWORD), ('width', wt.LONG), ('height', wt.LONG), ('planes', wt.WORD), ('bits', wt.WORD),
                ('compression', wt.DWORD), ('image_size', wt.DWORD), ('xppm', wt.LONG), ('yppm', wt.LONG),
                ('used', wt.DWORD), ('important', wt.DWORD)]


def _api():
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    user.GetAncestor.argtypes = [wt.HWND, wt.UINT]; user.GetAncestor.restype = wt.HWND
    user.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]; user.GetWindowLongW.restype = wt.LONG
    user.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
    user.GetDC.restype = wt.HDC; user.GetDC.argtypes = [wt.HWND]
    user.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    user.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC,
                                         ctypes.POINTER(wt.POINT), wt.DWORD, ctypes.POINTER(BLENDFUNCTION), wt.DWORD]
    gdi.CreateCompatibleDC.restype = wt.HDC; gdi.CreateCompatibleDC.argtypes = [wt.HDC]
    gdi.CreateDIBSection.restype = wt.HBITMAP
    gdi.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
    gdi.SelectObject.restype = wt.HGDIOBJ; gdi.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
    gdi.DeleteObject.argtypes = [wt.HGDIOBJ]; gdi.DeleteDC.argtypes = [wt.HDC]
    return user, gdi


def prepare(tk_window):
    """Turn a Tk toplevel into a layered, non-activating window; returns its HWND."""
    user, _ = _api()
    hwnd = user.GetAncestor(tk_window.winfo_id(), 2)
    user.SetWindowLongW(hwnd, GWL_EXSTYLE, user.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED | WS_EX_NOACTIVATE)
    return hwnd


def show(hwnd, bgra, size, x, y):
    """Blit premultiplied BGRA bytes (top-down rows) as the whole window at screen x, y."""
    user, gdi = _api()
    w, h = size
    screen = user.GetDC(None)
    memory = gdi.CreateCompatibleDC(screen)
    header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bitmap = gdi.CreateDIBSection(memory, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    try:
        ctypes.memmove(bits, bgra, w * h * 4)
        old = gdi.SelectObject(memory, bitmap)
        ok = user.UpdateLayeredWindow(hwnd, screen, ctypes.byref(wt.POINT(int(x), int(y))), ctypes.byref(wt.SIZE(w, h)),
                                      memory, ctypes.byref(wt.POINT(0, 0)), 0, ctypes.byref(BLENDFUNCTION(0, 0, 255, 1)), ULW_ALPHA)
        gdi.SelectObject(memory, old)
        return bool(ok)
    finally:
        gdi.DeleteObject(bitmap); gdi.DeleteDC(memory); user.ReleaseDC(None, screen)
