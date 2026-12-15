"""Helpers for the run scripts: keep_awake() and pause_if_double_clicked()."""
import sys


def keep_awake(on=True):
    """Ask Windows not to idle-sleep while this process runs (released on exit or with on=False)."""
    if sys.platform == "win32":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def _process_table():
    """pid -> (parent pid, executable name) for all processes (Windows)."""
    import ctypes
    from ctypes import wintypes

    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_char * 260)]

    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    entry, table = ENTRY(), {}
    entry.dwSize = ctypes.sizeof(ENTRY)
    ok = k32.Process32First(snap, ctypes.byref(entry))
    while ok:
        table[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile.decode(errors="ignore").lower())
        ok = k32.Process32Next(snap, ctypes.byref(entry))
    k32.CloseHandle(snap)
    return table


def pause_if_double_clicked():
    """Wait for Enter if the script was launched from Windows Explorer (double-click)."""
    if sys.platform != "win32":
        return
    try:
        import os
        table, pid = _process_table(), os.getpid()
        for _ in range(3):                              # python.exe <- py.exe launcher <- explorer.exe
            pid = table.get(pid, (0, ""))[0]
            name = table.get(pid, (0, ""))[1]
            if name == "explorer.exe":
                input("\nFinished. Press Enter to close this window.")
                return
            if name not in ("py.exe", "pyw.exe", "python.exe"):
                return
    except Exception:
        pass
