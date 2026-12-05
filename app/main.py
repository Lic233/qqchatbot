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
        from .ui.app import WINDOW_TITLE

        hwnd = ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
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
