"""F11 works over embedded video, without reserving it for other programs."""
import os
import sys


class DesktopKeys:
    def __init__(self):
        self.down = False
        self.user32 = None
        if sys.platform == 'win32':
            import ctypes
            from ctypes import wintypes as wt
            self.user32 = ctypes.windll.user32
            self.user32.GetForegroundWindow.restype = wt.HWND
            self.user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
            self.user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
            self.user32.GetAsyncKeyState.restype = ctypes.c_short

    def pressed(self, process_ids):
        if self.user32 is None:
            return False
        import ctypes
        from ctypes import wintypes as wt
        down = bool(self.user32.GetAsyncKeyState(0x7A) & 0x8000)
        edge = down and not self.down
        self.down = down
        if not edge:
            return False
        pid = wt.DWORD()
        self.user32.GetWindowThreadProcessId(self.user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value in {os.getpid(), *process_ids}
