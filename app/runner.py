"""子进程管理：启动 / 停止 / 重启机器人，顺便把日志和状态算出来。

设计原则：绝不在进程内 import 业务代码。
机器人跑在独立子进程里，崩了只影响它自己，界面还能显示退出码并一键重启。

状态的判断完全基于日志文案（[网关] / [事件] / [AI]），所以 qqbot/ 一行都不用改。
代价是：哪天日志文案改了，这里的计数会失准 —— 改文案时顺手看一眼 _consume()。
"""
from __future__ import annotations

import collections
import ctypes
import datetime
import os
import queue
import re
import subprocess
import threading
import time

from . import paths, store
from stop_signal import StopSignal, create as create_stop_signal

CREATE_NO_WINDOW = 0x08000000
LOG_ROTATE_BYTES = 8 * 1024 * 1024

# 日志里的关键文案
ONLINE_MARKS = ("[网关] 已就绪", "[网关] 会话已恢复")
OFFLINE_MARK = "[网关] 连接断开"
MESSAGE_PREFIXES = ("[事件] GROUP_AT_MESSAGE_CREATE", "[事件] GROUP_MESSAGE_CREATE")
AI_MARK = "[AI] 用了"
NAME_MARK = "[资料] 机器人名字："
ERROR_HINTS = ("失败：", "失败（", "Traceback (most recent call last)", "异常：")
GROUP_RE = re.compile(r"群=([0-9A-Za-z_-]+)")


def _decode(raw: bytes) -> str:
    """优先 UTF-8；打包版子进程偶尔会沿用系统编码（中文 Windows 是 GBK）。"""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("gbk", "replace")


# --------------------------------------------------------------------------
# 进程树：把机器人拉起的子进程（比如 GPT-SoVITS 服务）一起管住
# --------------------------------------------------------------------------

_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
_JobObjectExtendedLimitInformation = 9


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _BASIC_LIMIT(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BASIC_LIMIT),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _open_job():
    """建一个「句柄一关就把成员全杀掉」的作业对象。失败就返回 None。"""
    if os.name != "nt":
        return None
    try:
        import ctypes.wintypes as wt

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wt.HANDLE
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = _EXTENDED_LIMIT()
        info.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(
            job, _JobObjectExtendedLimitInformation,
            ctypes.byref(info), ctypes.sizeof(info),
        ):
            kernel32.CloseHandle(job)
            return None
        return job
    except Exception:  # noqa: BLE001 - 环境不支持就算了，退回普通子进程
        return None


def _join_job(job, process: subprocess.Popen[bytes]) -> None:
    if not job:
        return
    try:
        import ctypes.wintypes as wt

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
        kernel32.AssignProcessToJobObject(
            job, wt.HANDLE(int(process._handle))  # noqa: SLF001 - 没有公开句柄
        )
    except Exception:  # noqa: BLE001
        pass


def _close_job(job) -> None:
    if not job:
        return
    try:
        import ctypes.wintypes as wt

        ctypes.WinDLL("kernel32").CloseHandle(wt.HANDLE(job))
    except Exception:  # noqa: BLE001
        pass


class BotRunner:
    """一个机器人的生命周期。所有状态变化都通过 events 队列告诉界面。"""

    def __init__(self, events: "queue.Queue[tuple[str, object]]") -> None:
        self.events = events
        self._lock = threading.Lock()
        self.process: subprocess.Popen[bytes] | None = None
        self.stop_signal: StopSignal | None = None
        self._job = None
        self._generation = 0
        self._manual_stop = False

        self.state = "idle"
        self.pid: int | None = None
        self.started_at: float | None = None
        self.connected_at: float | None = None
        self.last_exit: int | None = None
        self.last_error = ""
        self.bot_name = ""
        self.messages = 0
        self.ai_calls = 0
        self.errors = 0
        self.groups: dict[str, float] = {}
        self._day = datetime.date.today()
        self.history: collections.deque[str] = collections.deque(maxlen=1200)

    # -- 对外 -------------------------------------------------------------

    @property
    def running(self) -> bool:
        process = self.process
        return bool(process and process.poll() is None)

    def snapshot(self) -> dict[str, object]:
        return {
            "state": self.state,
            "pid": self.pid if self.running else None,
            "started_at": self.started_at,
            "connected_at": self.connected_at,
            "bot_name": self.bot_name,
            "messages": self.messages,
            "ai_calls": self.ai_calls,
            "errors": self.errors,
            "groups": len(self.groups),
            "last_exit": self.last_exit,
            "last_error": self.last_error,
            "running": self.running,
        }

    def start(self) -> bool:
        with self._lock:
            if self.running:
                return False
            _rotate_log()
            self._manual_stop = False
            self._generation += 1
            generation = self._generation
            self.connected_at = None
            self.last_exit = None
            self._reset_daily()
            self._set_state("starting")
            self._close_signal()
            self._drop_job()
            self.stop_signal = create_stop_signal()
            try:
                self.process = subprocess.Popen(
                    paths.bot_command(),
                    cwd=str(paths.ROOT),
                    env=self._env(self.stop_signal.name),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    bufsize=0,
                    creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except OSError as error:
                self.last_error = f"启动失败：{error}"
                self._set_state("failed")
                return False
            self.pid = self.process.pid
            # 作业对象：机器人拉起的语音服务这类孙进程也归它管，
            # 机器人一退出（或崩掉）就把整棵树收干净，不留孤儿进程。
            self._job = _open_job()
            _join_job(self._job, self.process)
        self._push("state")
        threading.Thread(
            target=self._pump, args=(self.process, generation), daemon=True
        ).start()
        return True

    def stop(self, wait: float = 15.0) -> None:
        """优雅停止：先通知机器人自己收工，超时才强制结束。

        直接 terminate 有可能正好砍在写 JSON 存档的中间，把文件写成半截。
        """
        with self._lock:
            process = self.process
            if not process or process.poll() is not None:
                return
            self._manual_stop = True
            self._set_state("stopping")
            signal_obj = self.stop_signal
        if signal_obj is not None:
            signal_obj.set()
        try:
            process.wait(timeout=wait)
            return
        except subprocess.TimeoutExpired:
            self.last_error = "停止超时，强制结束进程"
        process.terminate()
        try:
            process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            process.kill()

    def restart(self) -> bool:
        if self.running:
            self.stop()
        # 等读取线程把尾巴收干净，避免新进程收到旧进程的状态
        for _ in range(50):
            if not self.running:
                break
            time.sleep(0.1)
        return self.start()

    def check_credentials(self, timeout: float = 40.0) -> tuple[bool, str]:
        """跑一次 official_bot.py --check，验 AppID / Secret 和网关。"""
        try:
            completed = subprocess.run(
                paths.bot_command("--check"),
                cwd=str(paths.ROOT),
                env=self._env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired:
            return False, "超时，网络可能不通"
        except OSError as error:
            return False, f"启动失败：{error}"
        text = (completed.stdout or b"").decode("utf-8", "replace")
        text += (completed.stderr or b"").decode("utf-8", "replace")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if completed.returncode == 0:
            return True, lines[-1] if lines else "鉴权成功"
        detail = lines[-1] if lines else f"退出码 {completed.returncode}"
        return False, detail

    def run_selftest(self, timeout: float = 300.0) -> tuple[bool, str]:
        try:
            completed = subprocess.run(
                paths.bot_command("--selftest"),
                cwd=str(paths.ROOT),
                env=self._env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except (subprocess.TimeoutExpired, OSError) as error:
            return False, f"自检没能跑完：{error}"
        output = (completed.stdout or b"") + (completed.stderr or b"")
        text = _decode(output)
        # 之前这里只返回一句结论，所谓的「详情在日志页」其实一行也没有。
        # 将完整输出送回统一消息泵，成功和失败都能回看、筛选。
        for line in text.splitlines():
            if not line.strip():
                continue
            entry = f"[自检] {line}"
            self.history.append(entry)
            self.events.put(("line", entry))
        ok = completed.returncode == 0 and "自检全部通过" in text
        return ok, "自检全部通过" if ok else "自检有失败项，详情在日志页"

    # -- 内部 -------------------------------------------------------------

    def _env(self, stop_name: str = "") -> dict[str, str]:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["QQCHATBOT_CONFIG_DIR"] = str(paths.CONFIG_DIR)
        env["QQCHATBOT_DATA_DIR"] = str(paths.DATA_DIR)
        env["QQCHATBOT_LOG"] = str(paths.LOG_FILE)
        if stop_name:
            env["QQBOT_STOP_EVENT"] = stop_name
        env.update(store.settings_env(store.load_settings()))
        return env

    def _close_signal(self) -> None:
        signal_obj, self.stop_signal = self.stop_signal, None
        if signal_obj is not None:
            signal_obj.close()

    def _drop_job(self) -> None:
        job, self._job = self._job, None
        _close_job(job)

    def _pump(self, process: subprocess.Popen[bytes], generation: int) -> None:
        stream = process.stdout
        if stream is not None:
            for raw in iter(stream.readline, b""):
                text = _decode(raw).rstrip("\r\n")
                if not text:
                    continue
                self.history.append(text)
                self._consume(text)
                self.events.put(("line", text))
        code = process.wait()
        if generation != self._generation:
            return
        self._close_signal()
        self._drop_job()
        self.last_exit = code
        if self._manual_stop or code == 0:
            self._set_state("stopped")
        else:
            self._set_state("failed")
        self._push("state")
        self.events.put(("exit", code))

    def _consume(self, text: str) -> None:
        today = datetime.date.today()
        if today != self._day:
            self._day = today
            self.messages = 0
            self.ai_calls = 0
            self.errors = 0
            self.groups.clear()

        changed = False

        if any(prefix in text for prefix in MESSAGE_PREFIXES):
            self.messages += 1
            match = GROUP_RE.search(text)
            if match:
                self.groups[match.group(1)] = time.time()
            changed = True

        if AI_MARK in text:
            self.ai_calls += 1
            changed = True

        if any(hint in text for hint in ERROR_HINTS):
            self.errors += 1
            self.last_error = text
            changed = True

        if NAME_MARK in text:
            self.bot_name = text.split(NAME_MARK, 1)[1].strip()
            changed = True

        if any(mark in text for mark in ONLINE_MARKS):
            self.connected_at = time.time()
            self._set_state("online")
        elif OFFLINE_MARK in text and self.state == "online":
            self._set_state("reconnecting")

        if changed:
            self._push("stats")

    def _reset_daily(self) -> None:
        self._day = datetime.date.today()
        self.messages = 0
        self.ai_calls = 0
        self.errors = 0
        self.groups.clear()
        self._push("stats")

    def _set_state(self, state: str) -> None:
        if self.state == state:
            return
        self.state = state
        self._push("state")

    def _push(self, kind: str) -> None:
        self.events.put((kind, self.snapshot()))


def _rotate_log() -> None:
    path = paths.LOG_FILE
    try:
        if path.exists() and path.stat().st_size > LOG_ROTATE_BYTES:
            target = path.with_suffix(".log.1")
            if target.exists():
                target.unlink()
            path.rename(target)
    except OSError:
        pass
