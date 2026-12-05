"""控制台入口：单实例检查、异常兜底、拉起窗口。"""
from __future__ import annotations

import ctypes
import os
import queue
import sys
import time
import traceback

_MUTEX = None


def _fatal(message: str) -> None:
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is not None:
            QMessageBox.critical(None, "QQBot 控制台", message)
            return
    except Exception:  # noqa: BLE001 - 没有 Qt 就退回系统弹窗
        pass
    try:
        ctypes.windll.user32.MessageBoxW(None, message, "QQBot 控制台", 0x10)
    except Exception:  # noqa: BLE001
        print(message, file=sys.stderr)


def _notice(message: str) -> None:
    """不是错误的提示：只在唤不到已有窗口时用，别吓人。"""
    try:
        ctypes.windll.user32.MessageBoxW(None, message, "QQBot 控制台", 0x40)
    except Exception:  # noqa: BLE001
        print(message, file=sys.stderr)


def _focus_existing() -> bool:
    """把已在运行的窗口叫到前面，返回是否真的叫起来了。

    窗口是被 Qt hide() 藏起来（关到托盘）的，外部进程用 ShowWindow 硬拉
    只会把原生窗口层顶出来，Qt 这边仍认为窗口是隐藏的，结果就是「窗口
    存在但画不出来」。所以这里只发一条自定义消息，让运行中的实例自己在
    Qt 里 show_window()；发完再试着把焦点抢过来。
    """
    try:
        from .ui.app import WINDOW_TITLE, show_message_id
    except Exception:  # noqa: BLE001 - 连窗口标题都拿不到，肯定叫不醒
        return False

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.FindWindowW.restype = ctypes.c_void_p
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    msg_id = show_message_id()

    for attempt in range(3):
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if not hwnd:
            # 窗口还没建出来（刚启动那一瞬间）或已经销毁，稍等再试
            time.sleep(0.2)
            continue

        # 让运行中的实例自己用 Qt 显示窗口（消息异步，给它一点处理时间）
        if msg_id:
            user32.PostMessageW(hwnd, msg_id, 0, 0)
        time.sleep(0.25)
        if not user32.IsWindowVisible(hwnd):
            time.sleep(0.3 * (attempt + 1))
            if not user32.IsWindowVisible(hwnd):
                continue

        # 窗口出来了就顺带抢一下前台；抢不到也算了，窗口已经可见
        foreground = user32.GetForegroundWindow()
        if foreground != hwnd:
            this_thread = kernel32.GetCurrentThreadId()
            front_thread = (
                user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
            )
            attached = bool(front_thread) and bool(
                user32.AttachThreadInput(this_thread, front_thread, True)
            )
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            if attached:
                user32.AttachThreadInput(this_thread, front_thread, False)
            if user32.GetForegroundWindow() != hwnd:
                user32.SwitchToThisWindow(hwnd, True)
        return True
    return False


def _acquire_mutex() -> object | None:
    """Windows 具名互斥量：第二个实例直接退出，把已有窗口叫到前面。

    同一 AppID 开两只会互相踢下线，所以这一步是必需的，不是体验优化。
    调试界面时可以用 QQBOT_CONSOLE_ALLOW_MULTI=1 临时绕开。
    """
    global _MUTEX
    if sys.platform != "win32":
        return True
    if os.getenv("QQBOT_CONSOLE_ALLOW_MULTI", "").strip().lower() in {
        "1", "true", "yes", "on"
    }:
        return True
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, "Local\\QQBotConsole-1")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if _focus_existing():
            return None
        # 叫不醒就别一声不吭地退掉，否则用户只会觉得「双击没反应」
        _notice(
            "已经有一个「QQBot 控制台」在运行，但没能把它叫到前面。\n\n"
            "· 看右下角托盘：点一下那里的图标就能打开\n"
            "· 托盘里也没有的话，去任务管理器结束 QQBot.exe / pythonw.exe 再启动"
        )
        return None
    _MUTEX = handle
    return handle


def _install_excepthook() -> None:
    """槽函数里的异常默认只打到 stderr，打包成 windowed exe 后没人看得见。
    统一记到 data/gui-error.log，出问题能直接发给别人看。"""

    def hook(exc_type, exc, tb) -> None:
        detail = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            from . import paths

            with (paths.DATA_DIR / "gui-error.log").open(
                "a", encoding="utf-8"
            ) as handle:
                handle.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}]\n")
                handle.write(detail)
        except OSError:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


def main() -> int:
    try:
        import PySide6  # noqa: F401 - 提前失败，给个能看懂的提示
        from PySide6.QtWidgets import QApplication
    except Exception:  # noqa: BLE001
        _fatal(
            "这个 Python 没装 PySide6，界面起不来。\n\n"
            "先装依赖：py -3.12 -m pip install PySide6\n"
            "或者在源码目录用命令行跑：python official_bot.py"
        )
        return 3

    if _acquire_mutex() is None:
        return 0

    from . import fonts, theme
    from .runner import BotRunner
    from .ui.app import ConsoleApp
    from .ui.widgets import app_icon

    _install_excepthook()

    QApplication.setApplicationName("QQBot 控制台")
    QApplication.setOrganizationName("QQBot")
    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    application.setWindowIcon(app_icon(256))

    # 字体随包发布，先注册再套样式表，这样样式表里写 "MiSans" 才命中
    fonts.apply_to_application(application)
    application.setStyleSheet(theme.STYLESHEET)

    commands: "queue.Queue[tuple[str, object]]" = queue.Queue()
    runner = BotRunner(commands)
    try:
        window = ConsoleApp(runner, commands)
        window.show()
        return application.exec()
    except Exception:  # noqa: BLE001 - 界面崩了要给用户看到原因
        detail = traceback.format_exc()
        try:
            from . import paths

            (paths.DATA_DIR / "gui-error.log").write_text(detail, encoding="utf-8")
        except Exception:  # noqa: BLE001 - 写日志失败也要把错误弹出来
            pass
        _fatal("界面启动失败：\n\n" + detail[-1200:])
        return 1
    finally:
        runner.stop()


if __name__ == "__main__":
    raise SystemExit(main())
