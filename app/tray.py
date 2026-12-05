"""系统托盘：关窗口不退出，缩到右下角继续跑。

Qt 的 QSystemTrayIcon 必须在主线程创建，菜单回调也跑在主线程，
所以这里和界面一样，只往命令队列里塞消息，业务动作仍旧交给主窗口执行。
"""
from __future__ import annotations

import queue

from . import theme

MENU_SHOW = "打开控制台"
MENU_QUIT = "退出控制台"
# 托盘菜单不吃 MiSans：系统级弹出菜单用雅黑更贴合 Windows 外观
MENU_FONT = "Microsoft YaHei"


class Tray:
    def __init__(self, commands: "queue.Queue[tuple[str, object]]") -> None:
        self.commands = commands
        self.icon = None
        self.available = False
        self._menu = None
        self._toggle_action = None
        self._running = False
        self._title = "QQBot 控制台"
        self._qicon = None

    def start(self) -> bool:
        try:
            from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
        except Exception:  # noqa: BLE001 - 没装 Qt 就算了，界面还能用
            return False

        app = QApplication.instance()
        if app is None or not QSystemTrayIcon.isSystemTrayAvailable():
            return False

        from .ui.widgets import app_icon

        menu = QMenu()
        self._style_menu(menu)
        show_action = menu.addAction(MENU_SHOW)
        show_action.triggered.connect(self._on_show)
        self._toggle_action = menu.addAction(self._toggle_label())
        self._toggle_action.triggered.connect(self._on_toggle)
        restart_action = menu.addAction("重启机器人")
        restart_action.triggered.connect(self._on_restart)
        menu.addSeparator()
        quit_action = menu.addAction(MENU_QUIT)
        quit_action.triggered.connect(self._on_quit)

        self._qicon = app_icon(64)
        icon = QSystemTrayIcon(self._qicon, app)
        icon.setToolTip(self._title)
        icon.setContextMenu(menu)
        icon.activated.connect(self._on_activated)
        icon.show()

        self._menu = menu
        self.icon = icon
        self.available = True
        return True

    def update(self, running: bool, state: str) -> None:
        self._running = running
        _color, label = theme.STATE_STYLE.get(state, theme.STATE_STYLE["idle"])
        self._title = f"QQBot 控制台 · {label}"
        icon = self.icon
        if icon is None:
            return
        try:
            icon.setToolTip(self._title)
            if self._toggle_action is not None:
                self._toggle_action.setText(self._toggle_label())
        except Exception:  # noqa: BLE001 - 托盘已经没了，忽略
            pass

    def notify(self, message: str, title: str = "QQBot 控制台") -> None:
        icon = self.icon
        if icon is None:
            return
        try:
            from PySide6.QtWidgets import QSystemTrayIcon

            icon.showMessage(title, message, QSystemTrayIcon.Information, 4000)
        except Exception:  # noqa: BLE001 - 通知失败不影响主流程
            pass

    def stop(self) -> None:
        icon = self.icon
        self.icon = None
        self.available = False
        if icon is not None:
            try:
                icon.hide()
                icon.setContextMenu(None)
            except Exception:  # noqa: BLE001
                pass
        self._menu = None

    # -- 菜单 -------------------------------------------------------------

    @staticmethod
    def _style_menu(menu) -> None:
        """托盘菜单单独设字体：QSS 的字体比 setFont 优先，两边都写成雅黑才稳。"""
        from PySide6.QtGui import QFont

        menu.setFont(QFont(MENU_FONT, 9))
        menu.setStyleSheet(
            f"QMenu {{ background: {theme.CARD}; border: 1px solid {theme.BORDER_STRONG};"
            f" border-radius: 10px; padding: 6px; }}"
            f"QMenu::item {{ padding: 7px 22px; border-radius: 7px; color: {theme.TEXT}; }}"
            f"QMenu::item:selected {{ background: {theme.ACCENT_SOFT}; color: {theme.ACCENT}; }}"
            f"QMenu::item:disabled {{ color: {theme.DIM}; }}"
            f"QMenu::separator {{ height: 1px; background: {theme.BORDER};"
            f" margin: 6px 10px; }}"
        )

    def _toggle_label(self) -> str:
        return "停止机器人" if self._running else "启动机器人"

    def _on_activated(self, reason) -> None:
        from PySide6.QtWidgets import QSystemTrayIcon

        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.commands.put(("cmd", "show"))

    def _on_show(self, *_args) -> None:
        self.commands.put(("cmd", "show"))

    def _on_toggle(self, *_args) -> None:
        self.commands.put(("cmd", "toggle"))

    def _on_restart(self, *_args) -> None:
        self.commands.put(("cmd", "restart"))

    def _on_quit(self, *_args) -> None:
        self.commands.put(("cmd", "quit"))
