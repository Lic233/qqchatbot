"""主窗口：左侧导航 + 右侧页面，托盘常驻，关窗不退出。

线程模型很简单：所有子进程回调只往 queue 里塞消息，界面用定时器轮询消费。
Qt 只允许主线程碰控件，这样不需要任何锁。
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QGraphicsDropShadowEffect, QLabel,
    QMainWindow, QMessageBox, QSizePolicy, QStackedWidget, QWidget,
)

from .. import __version__, paths, store, theme
from ..tray import Tray
from .page_about import AboutPage
from .page_config import ConfigPage
from .page_logs import LogPage
from .page_overview import OverviewPage
from .titlebar import TitleBar
from .widgets import (
    StatusDot, Toast, app_icon, app_pixmap, hbox, nav_button, soft_shadow, vbox,
)

WINDOW_TITLE = "QQBot 控制台"
# 第二个实例唤起第一个实例用的自定义消息：两边用同一个字符串注册，
# 系统保证拿到同一个消息号。收到就走托盘同款 ("cmd", "show") 路径，
# 由 Qt 自己把窗口显示出来——外部用 ShowWindow 硬拉会和 Qt 的隐藏状态错位。
_SHOW_MSG_NAME = "QQBotConsoleShow"
_show_msg_id = 0


def show_message_id() -> int:
    """RegisterWindowMessageW 的结果全系统一致，拿不到（非 win32）返回 0。"""
    global _show_msg_id
    if sys.platform == "win32" and not _show_msg_id:
        import ctypes

        _show_msg_id = int(ctypes.windll.user32.RegisterWindowMessageW(_SHOW_MSG_NAME))
    return _show_msg_id
# (页面 key, 导航文字, 眉题)
NAV_ITEMS = (
    ("overview", "概览", "DASHBOARD"),
    ("logs", "日志", "LIVE OUTPUT"),
    ("config", "配置", "SETTINGS"),
    ("about", "关于", "ABOUT"),
)

RAIL_WIDTH = 74


class ConsoleApp(QMainWindow):
    def __init__(self, runner, commands: "queue.Queue[tuple[str, object]]"):
        super().__init__()
        self.runner = runner
        self.queue = commands
        self.deferred: "queue.Queue" = queue.Queue()
        self.tray = Tray(commands)
        self._quitting = False
        self._tray_hint_shown = False
        self._action_in_progress = False
        self._current_action = ""
        # 原生窗口句柄：nativeEvent 里绝不能调 winId()，会递归触创建把进程搞崩
        self._hwnd = 0

        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowIcon(app_icon(256))
        self.setObjectName("root")
        self.setStyleSheet(theme.STYLESHEET)
        # 无边框：标题栏和窗口按钮都自己画，缩放交给 WM_NCHITTEST
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setMinimumSize(1000, 680)
        self.resize(1160, 840)

        self._build_shell()

        self.pages: dict[str, QWidget] = {}
        self._current_page = ""
        self._build_pages()

        self.toast_bar = Toast(self)
        self._center_on_screen()
        QTimer.singleShot(60, self._apply_window_style)

        # 消息泵：60ms 一次，够跟手也不占 CPU
        self._pump_timer = QTimer(self)
        self._pump_timer.setInterval(60)
        self._pump_timer.timeout.connect(self._pump)
        self._pump_timer.start()

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start()

        # 拖拽缩放时先把投影摘掉，松手再装回去：
        # QGraphicsDropShadowEffect 每帧都要重算整块图层，大卡片特别贵。
        self._frozen_shadows: list = []
        self._thaw_timer = QTimer(self)
        self._thaw_timer.setSingleShot(True)
        self._thaw_timer.setInterval(200)
        self._thaw_timer.timeout.connect(self._thaw_shadows)

        self._last_tick = 0.0
        QTimer.singleShot(300, self.boot)

    # ------------------------------------------------------------------
    # 诊断
    # ------------------------------------------------------------------

    def _trace(self, message: str) -> None:
        if not os.getenv("QQBOT_CONSOLE_TRACE", "").strip():
            return
        try:
            with (paths.DATA_DIR / "ui-trace.log").open("a", encoding="utf-8") as handle:
                handle.write(f"{time.strftime('%H:%M:%S')} {message}\n")
        except OSError:
            pass

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------

    def _center_on_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        x = max(0, area.x() + (area.width() - self.width()) // 2)
        y = max(0, area.y() + (area.height() - self.height()) // 2 - 20)
        self.move(x, y)

    def _apply_window_style(self) -> None:
        """无边框窗口的收尾：补上可缩放边框 + Win11 圆角。

        Qt 的 FramelessWindowHint 会把窗口做成纯 WS_POPUP，没有 WS_THICKFRAME，
        所以之前把边框映射成 HTLEFT 也不会真的缩放。这里补回这个样式位，
        再用 WM_NCCALCSIZE 把系统算出来的边框吃掉，视觉上仍然是无边框。
        """
        if sys.platform != "win32":
            return
        try:
            import ctypes

            hwnd = int(self.winId())
            self._hwnd = hwnd
            user32 = ctypes.windll.user32
            GWL_STYLE = -16
            WS_THICKFRAME = 0x00040000
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            if not style & WS_THICKFRAME:
                user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_THICKFRAME)
                # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
                user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0004 | 0x0020)

            # DWMWA_WINDOW_CORNER_PREFERENCE = 33，ROUND = 2
            pref = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref)
            )
        except Exception:  # noqa: BLE001 - 老系统没有这些属性，方角也能用
            pass

    def nativeEvent(self, eventType, message):
        """边框交还给系统做缩放，内部点击一律交回 Qt。

        - WM_NCCALCSIZE：让客户区等于整窗，系统算出来的边框被吃掉
        - WM_NCHITTEST：窗口四周 6px 映射成缩放热区
        """
        if sys.platform != "win32":
            return super().nativeEvent(eventType, message)
        try:
            import ctypes
            import ctypes.wintypes as wt

            hwnd = self._hwnd
            if not hwnd:
                return super().nativeEvent(eventType, message)
            if bytes(eventType) != b"windows_generic_MSG":
                return super().nativeEvent(eventType, message)
            msg = wt.MSG.from_address(int(message))
            if msg.message == show_message_id():
                # 另一个实例在叫我们：走托盘同款路径，用 Qt 把窗口真正显示出来
                self.queue.put(("cmd", "show"))
                return True, 0
            if msg.message == 0x0083:  # WM_NCCALCSIZE
                # 最大化时交给系统算，否则内容会顶到屏幕边缘外
                if msg.wParam and not ctypes.windll.user32.IsZoomed(hwnd):
                    return True, 0
                return super().nativeEvent(eventType, message)
            # WM_NCHITTEST；最大化时不需要热区
            if msg.message != 0x0084 or self.isMaximized():
                return super().nativeEvent(eventType, message)

            x = ctypes.c_short(msg.lParam & 0xFFFF).value
            y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
            rect = wt.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            margin = max(4, int(6 * self.devicePixelRatioF()))
            left = x < rect.left + margin
            right = x >= rect.right - margin
            top = y < rect.top + margin
            bottom = y >= rect.bottom - margin
            if not (left or right or top or bottom):
                return super().nativeEvent(eventType, message)

            hit = 0
            if top and left:
                hit = 13   # HTTOPLEFT
            elif top and right:
                hit = 14   # HTTOPRIGHT
            elif bottom and left:
                hit = 16   # HTBOTTOMLEFT
            elif bottom and right:
                hit = 17   # HTBOTTOMRIGHT
            elif left:
                hit = 10   # HTLEFT
            elif right:
                hit = 11   # HTRIGHT
            elif top:
                hit = 12   # HTTOP
            elif bottom:
                hit = 15   # HTBOTTOM
            if hit:
                return True, hit
        except Exception:  # noqa: BLE001 - 解析失败就当普通点击
            return super().nativeEvent(eventType, message)
        return super().nativeEvent(eventType, message)

    def _build_shell(self) -> None:
        shell = QWidget(self)
        shell.setObjectName("shell")
        self.setCentralWidget(shell)
        column = vbox(shell, spacing=0)

        self.titlebar = TitleBar(shell)
        column.addWidget(self.titlebar)

        body = QWidget(shell)
        body.setObjectName("shell")
        body_row = hbox(body, (12, 2, 0, 12), 0)
        body_row.addWidget(self._build_rail())

        # ---- 右侧内容容器 ----------------------------------------------
        self.content = QWidget(body)
        self.content.setObjectName("page")
        content_layout = vbox(self.content, (20, 20, 24, 24), 0)
        self.stack = QStackedWidget(self.content)
        # 页面里的长文案只决定 sizeHint，不该反过来撑大窗口；
        # 交给布局按可用宽度分配，右侧按钮才不会被挤出边框。
        self.stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        content_layout.addWidget(self.stack)
        body_row.addWidget(self.content, 1)
        column.addWidget(body, 1)

    def _build_rail(self) -> QFrame:
        """左侧图标栏：只有图标和小字，选中一格变白底描边，和 NapCat 那种侧栏一样。"""
        rail = QFrame(self)
        rail.setObjectName("rail")
        rail.setFixedWidth(RAIL_WIDTH)
        soft_shadow(rail, blur=26, dy=8, alpha=26)
        side = vbox(rail, (0, 14, 0, 14), 4)

        logo = QLabel(rail)
        logo.setPixmap(app_pixmap(38))
        logo.setFixedSize(38, 38)
        logo.setToolTip(f"QQBot 控制台 v{__version__}")
        side.addWidget(logo, 0, Qt.AlignHCenter)
        side.addSpacing(16)

        self.nav_buttons: dict[str, QPushButton] = {}
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for key, label, _eyebrow_text in NAV_ITEMS:
            button = nav_button(rail, key, label, lambda k=key: self.show_page(k))
            side.addWidget(button)
            self.nav_buttons[key] = button
            self._nav_group.addButton(button)

        side.addStretch(1)

        # ---- 底部状态：一个灯 + 两个字，够看就行 ------------------------
        status = QWidget(rail)
        status_column = vbox(status, spacing=5)
        self.status_dot = StatusDot(status, theme.DIM, 9)
        self.status_label = QLabel("待命", status)
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(
            f"color: {theme.DIM}; font-size: {theme.FONT_TINY + 1}px;"
            " font-weight: 600;"
        )
        status_column.addWidget(self.status_dot, 0, Qt.AlignHCenter)
        status_column.addWidget(self.status_label)
        side.addWidget(status, 0, Qt.AlignHCenter)
        return rail

    def _build_pages(self) -> None:
        self.overview_page = OverviewPage(self.stack, self)
        self.logs_page = LogPage(self.stack)
        self.config_page = ConfigPage(self.stack, self)
        self.about_page = AboutPage(self.stack, self)

        self.pages = {
            "overview": self.overview_page,
            "logs": self.logs_page,
            "config": self.config_page,
            "about": self.about_page,
        }
        for page in self.pages.values():
            self.stack.addWidget(page)
        self.show_page("overview")

    # ------------------------------------------------------------------
    # 窗口事件
    # ------------------------------------------------------------------

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._freeze_shadows()
        if hasattr(self, "toast_bar"):
            self.toast_bar.reposition()

    def _freeze_shadows(self) -> None:
        """缩放进行中先关掉投影，只留边框；停手 200ms 后恢复。"""
        if not self._frozen_shadows:
            for widget in QApplication.allWidgets():
                effect = widget.graphicsEffect()
                if isinstance(effect, QGraphicsDropShadowEffect) and effect.isEnabled():
                    effect.setEnabled(False)
                    self._frozen_shadows.append(effect)
        self._thaw_timer.start()

    def _thaw_shadows(self) -> None:
        for effect in self._frozen_shadows:
            try:
                effect.setEnabled(True)
            except RuntimeError:  # 控件已经销毁，效果对象跟着没了
                pass
        self._frozen_shadows.clear()

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
            return
        if self.tray.available:
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                self.tray.notify("已收进托盘，机器人还在后台跑着")
            return
        event.ignore()
        self.quit_app()

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def boot(self) -> None:
        self.tray.start()
        snapshot = self.runner.snapshot()
        self._apply_snapshot(snapshot)
        self.overview_page.load_history(list(self.runner.history)[-8:])
        start_page = os.getenv("QQBOT_CONSOLE_START_PAGE", "").strip()
        if start_page in self.pages:
            self.show_page(start_page)
        if not store.has_credentials():
            self._trace("没有凭据，切到配置页")
            self.show_page("config")
            self.toast("还差凭据：填好 AppID 和 AppSecret，机器人才能连上 QQ")
            return
        self._trace("有凭据，自动启动")
        if os.getenv("QQBOT_CONSOLE_NO_AUTOSTART", "").strip().lower() in {
            "1", "true", "yes", "on"
        }:
            return
        self.start_bot(silent=True)

    def quit_app(self) -> None:
        """退出控制台：不再多问一句，直接把机器人停掉再结束进程。"""
        if self._quitting:
            return
        self._quitting = True
        self._pump_timer.stop()
        self._tick_timer.stop()
        try:
            self.runner.stop()
        finally:
            self.tray.stop()
            self.close()
            QApplication.instance().quit()

    # ------------------------------------------------------------------
    # 机器人操作
    # ------------------------------------------------------------------

    def start_bot(self, silent: bool = False) -> None:
        if self.runner.running or self._action_in_progress:
            return
        if not store.has_credentials():
            self.show_page("config")
            self.toast("还差凭据：先填 AppID 和 AppSecret")
            return
        self._run_bot_action(
            "start", self.runner.start, "正在启动机器人…", silent=silent
        )

    def stop_bot(self) -> None:
        if self.runner.running and not self._action_in_progress:
            self._run_bot_action("stop", self.runner.stop, "机器人已安全停止")

    def restart_bot(self) -> None:
        if self._action_in_progress:
            return
        if not store.has_credentials():
            self.show_page("config")
            self.toast("还差凭据：先填 AppID 和 AppSecret")
            return
        if not self.runner.running:
            self.start_bot()
            return
        self._run_bot_action(
            "restart", self.runner.restart, "已重启，正在重新连接 QQ 网关"
        )

    def _run_bot_action(self, name: str, action, success_message: str,
                        silent: bool = False) -> None:
        """进程停止可能等待十几秒，放到工作线程里，避免冻结整个窗口。"""
        self._action_in_progress = True
        self._current_action = name
        self._apply_snapshot(self.runner.snapshot())
        error_message = ""

        def work() -> None:
            nonlocal error_message
            ok = True
            try:
                ok = action() is not False
            except Exception as error:  # noqa: BLE001 - 操作失败要回到界面反馈
                ok = False
                error_message = str(error) or type(error).__name__

            def done() -> None:
                self._action_in_progress = False
                self._current_action = ""
                if self._quitting:
                    return
                self._apply_snapshot(self.runner.snapshot())
                if silent:
                    return
                if ok:
                    self.toast(success_message)
                else:
                    self.toast(error_message or "操作失败，原因见「日志」页")

            self.defer(done)

        threading.Thread(target=work, daemon=True, name=f"bot-{name}").start()

    def toggle_bot(self) -> None:
        if self.runner.running:
            self.stop_bot()
        else:
            self.start_bot()

    def on_config_saved(self, needs_restart: bool = True) -> None:
        if needs_restart and self.runner.running:
            self.toast("已保存。重启机器人后生效")

    # ------------------------------------------------------------------
    # 页面与提示
    # ------------------------------------------------------------------

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None or key == self._current_page:
            return
        # 离开配置页时，有没保存的改动就先问一句
        if self._current_page == "config" and not self._confirm_leave_config():
            self.nav_buttons["config"].setChecked(True)
            return
        self._current_page = key
        self.stack.setCurrentWidget(page)
        for name, button in self.nav_buttons.items():
            button.setChecked(name == key)
        self._trace(f"show_page {key}")

    def _confirm_leave_config(self) -> bool:
        """配置页有未保存改动时，问用户要不要先保存。返回 False 表示不走了。"""
        if not self.config_page.is_dirty():
            return True
        choice = self._ask_save_config()
        if choice == "cancel":
            return False
        if choice == "save":
            return bool(self.config_page.save_all())
        if choice == "discard":
            self.config_page.revert_to_saved()
            self.toast("已放弃未保存的改动")
        return True

    def _ask_save_config(self) -> str:
        """弹框问一句，返回 save / discard / cancel。测试里可以覆写掉。"""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.NoIcon)
        box.setWindowTitle("改动还没保存")
        box.setText("「配置」页有改动还没保存，离开后这些改动不会生效。")
        box.setInformativeText("要先保存再离开吗？")
        save_button = box.addButton("保存并离开", QMessageBox.AcceptRole)
        save_button.setObjectName("primary")
        save_button.setMinimumWidth(104)
        # objectName 是加进对话框之后才改的，得手动重新套一次样式表
        save_button.style().unpolish(save_button)
        save_button.style().polish(save_button)
        discard_button = box.addButton("放弃改动", QMessageBox.DestructiveRole)
        box.addButton("留在这页", QMessageBox.RejectRole)
        box.setDefaultButton(save_button)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_button:
            return "save"
        if clicked is discard_button:
            return "discard"
        return "cancel"

    def toast(self, text: str) -> None:
        self.toast_bar.show_text(text)

    def defer(self, action) -> None:
        """给子线程用：把回调交回主线程执行。"""
        self.deferred.put(action)

    def show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------------
    # 消息泵
    # ------------------------------------------------------------------

    def _pump(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                self._dispatch(kind, payload)
        except queue.Empty:
            pass

        try:
            while True:
                action = self.deferred.get_nowait()
                try:
                    action()
                except Exception:  # noqa: BLE001 - 单个回调出错不能拖死界面
                    pass
        except queue.Empty:
            pass

    def _dispatch(self, kind: str, payload) -> None:
        if kind == "line":
            text = str(payload)
            self.logs_page.append(text)
            self.overview_page.append_log(text)
            return
        if kind in {"state", "stats"}:
            self._apply_snapshot(
                payload if isinstance(payload, dict) else self.runner.snapshot()
            )
            return
        if kind == "exit":
            code = int(payload)
            # 手动停止时进程也是非 0 退出的，别把它当崩溃弹提示
            if not self._quitting and self.runner.state == "failed":
                self.toast(f"机器人退出了（代码 {code}），去「日志」页看原因")
                self.tray.notify(f"机器人退出，退出码 {code}")
            return
        if kind == "cmd":
            self._handle_command(str(payload))

    def _handle_command(self, command: str) -> None:
        if command == "show":
            self.show_window()
        elif command == "toggle":
            self.toggle_bot()
        elif command == "restart":
            self.restart_bot()
        elif command == "quit":
            self.quit_app()

    def _apply_snapshot(self, snapshot: dict) -> None:
        view = dict(snapshot)
        view["busy"] = self._action_in_progress
        view["action"] = self._current_action
        self.overview_page.update_snapshot(view)
        state = str(snapshot.get("state") or "idle")
        color, label = theme.STATE_STYLE.get(state, theme.STATE_STYLE["idle"])
        self.status_dot.set(color, state in theme.STATE_BUSY)
        self.status_label.setText(label)
        self.status_label.setStyleSheet(
            f"color: {color}; font-size: {theme.FONT_BODY + 1}px; font-weight: 600;"
        )
        self.tray.update(bool(snapshot.get("running")), state)

        # 功能开关是启动时以环境变量传下去的，运行中改了也不会生效，
        # 所以只在机器人停下时允许改。
        running = bool(snapshot.get("running")) or self._action_in_progress
        self.config_page.set_locked(running)

    def _tick(self) -> None:
        now = time.monotonic()
        if now - self._last_tick < 1.0:
            return
        self._last_tick = now
        if self.runner.state == "online":
            self.overview_page.refresh_uptime()
