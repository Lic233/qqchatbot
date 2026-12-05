"""跨进程「收工」信号。

控制台在拉起机器人之前建一个命名事件，把名字通过 QQBOT_STOP_EVENT 传下去；
机器人一边跑一边等这个事件，等到就正常收尾退出，而不是被 TerminateProcess 干掉。

Windows 用内核事件（SetEvent / WaitForSingleObject），其他平台退化成临时文件。
两边共用同一份实现，避免一边写事件一边查文件对不上。
"""
from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import uuid

if sys.platform == "win32":
    from ctypes import wintypes

    SYNCHRONIZE = 0x00100000
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateEventW.restype = wintypes.HANDLE
    _kernel32.CreateEventW.argtypes = [
        ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR,
    ]
    _kernel32.OpenEventW.restype = wintypes.HANDLE
    _kernel32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    _kernel32.SetEvent.restype = wintypes.BOOL
    _kernel32.SetEvent.argtypes = [wintypes.HANDLE]
    _kernel32.WaitForSingleObject.restype = wintypes.DWORD
    _kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class StopSignal:
    def __init__(self, name: str, handle: int | None = None) -> None:
        self.name = name
        self._handle = handle
        self._path = (
            None if sys.platform == "win32"
            else os.path.join(tempfile.gettempdir(), name + ".stop")
        )

    def set(self) -> None:
        if sys.platform == "win32":
            if self._handle:
                _kernel32.SetEvent(self._handle)
            return
        try:
            with open(self._path, "w", encoding="utf-8") as handle:
                handle.write("stop")
        except OSError:
            pass

    def is_set(self) -> bool:
        if sys.platform == "win32":
            if not self._handle:
                return False
            return _kernel32.WaitForSingleObject(self._handle, 0) == 0
        return bool(self._path and os.path.exists(self._path))

    def close(self) -> None:
        if sys.platform == "win32":
            if self._handle:
                _kernel32.CloseHandle(self._handle)
                self._handle = None
            return
        try:
            os.remove(self._path)
        except OSError:
            pass


def create() -> StopSignal:
    """控制台侧：建一个新的收工信号。"""
    token = uuid.uuid4().hex[:12]
    if sys.platform == "win32":
        name = f"Local\\QQBotStop-{os.getpid()}-{token}"
        handle = _kernel32.CreateEventW(None, True, False, name)
        return StopSignal(name, handle)
    return StopSignal(f"QQBotStop-{os.getpid()}-{token}")


def attach(name: str) -> StopSignal | None:
    """机器人侧：按名字接上控制台建的信号；命令行直接跑时拿不到就返回 None。"""
    name = (name or "").strip()
    if not name:
        return None
    if sys.platform == "win32":
        handle = _kernel32.OpenEventW(SYNCHRONIZE, False, name)
        if not handle:
            return None
        return StopSignal(name, handle)
    return StopSignal(name)
