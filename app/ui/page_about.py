"""关于页：版本、路径、环境，以及一个跑自检的入口。"""
from __future__ import annotations

import os
import platform
import sys
import threading

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from .. import __version__, paths, theme
from .widgets import (
    Card, Divider, ElideLabel, PageHeader, SectionTitle, app_pixmap, ghost_button,
    hbox, link_button, scroll_wrap, vbox,
)


class AboutPage(QWidget):
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.app = app

        outer = vbox(self)
        inner = QWidget(self)
        inner.setObjectName("page")
        column = vbox(inner, (0, 0, 6, 4), 0)
        outer.addWidget(scroll_wrap(inner))

        column.addWidget(PageHeader(
            self, "关于",
            "版本、运行路径和环境信息；想确认环境是否正常，也可以在这里跑一次离线自检",
            "ABOUT",
        ))
        column.addSpacing(22)

        # ---- 头部 -----------------------------------------------------
        head = Card(self, padding=0, vertical=False)
        head_row = head.content((24, 22, 24, 22), 18)

        logo = QLabel(head)
        logo.setPixmap(app_pixmap(64))
        logo.setFixedSize(64, 64)
        head_row.addWidget(logo, 0, Qt.AlignVCenter)

        text = QWidget(head)
        text_column = vbox(text, spacing=6)
        title = QLabel(f"QQBot 控制台 {__version__}", text)
        title.setObjectName("aboutName")
        desc = QLabel(
            "QQ 官方机器人的桌面控制台：机器人在独立进程里运行，"
            "这里负责启停、配置和看日志。",
            text,
        )
        desc.setObjectName("muted")
        desc.setWordWrap(True)
        text_column.addWidget(title)
        text_column.addWidget(desc)
        head_row.addWidget(text, 1)
        column.addWidget(head)
        column.addSpacing(14)

        # ---- 运行环境 -------------------------------------------------
        info = Card(self, padding=0)
        info_column = info.content((20, 18, 20, 16), 0)
        info_column.addWidget(SectionTitle(info, "运行环境"))

        rows = [
            ("项目目录", str(paths.ROOT)),
            ("配置目录", str(paths.CONFIG_DIR)),
            ("数据目录", str(paths.DATA_DIR)),
            ("日志文件", str(paths.LOG_FILE)),
            ("Python", f"{platform.python_version()} · "
                       f"{'打包运行' if paths.frozen() else sys.executable}"),
            ("系统", f"{platform.system()} {platform.release()}"),
        ]
        for label, value in rows:
            line = QWidget(info)
            row = hbox(line, (0, 9, 0, 9), 12)
            name = QLabel(label, line)
            name.setObjectName("muted")
            name.setFixedWidth(76)
            content = ElideLabel(value, line)
            content.setStyleSheet(
                f"color: {theme.TEXT}; font-size: {theme.FONT_BODY}px;"
            )
            row.addWidget(name, 0, Qt.AlignVCenter)
            row.addWidget(content, 1)
            info_column.addWidget(line)
            if label != rows[-1][0]:
                info_column.addWidget(Divider(info))

        actions = QWidget(info)
        action_row = hbox(actions, (0, 14, 0, 0), 12)
        self.selftest_button = ghost_button(actions, "开始自检", self._selftest, 108)
        self.selftest_label = QLabel(
            "不联网，大约 1～2 分钟，结果输出到「日志」页", actions
        )
        self.selftest_label.setObjectName("dim")
        action_row.addWidget(self.selftest_button)
        action_row.addWidget(self.selftest_label)
        action_row.addStretch(1)
        action_row.addWidget(link_button(actions, "打开项目目录", self._open_root))
        info_column.addWidget(actions)

        column.addWidget(info)
        column.addSpacing(14)

        # ---- 使用提示 -------------------------------------------------
        tips = Card(self, padding=0)
        tips_column = tips.content((20, 18, 20, 18), 10)
        tips_column.addWidget(SectionTitle(tips, "小贴士"))
        text_value = (
            "· 关窗口只是收进托盘，机器人继续在后台运行；点托盘图标可以把它叫回来\n"
            "· 同一个 AppID 只能开一个实例，否则两个连接会互相把对方踢下线\n"
            "· 命令行用法照旧可用：python official_bot.py --selftest / --check，或直接启动"
        )
        note = QLabel(text_value, tips)
        note.setObjectName("muted")
        note.setWordWrap(True)
        tips_column.addWidget(note)

        column.addWidget(tips)
        column.addStretch(1)

    # ------------------------------------------------------------------

    def _selftest(self) -> None:
        self.selftest_button.setEnabled(False)
        self.selftest_label.setText("自检进行中，请稍候…")
        self.selftest_label.setStyleSheet(f"color: {theme.AMBER};")

        def work() -> None:
            ok, message = self.app.runner.run_selftest()

            def done() -> None:
                self.selftest_button.setEnabled(True)
                self.selftest_label.setText(message)
                self.selftest_label.setStyleSheet(
                    f"color: {theme.GREEN if ok else theme.RED};"
                )
                self.app.logs_page.append(f"[自检] {message}")
                self.app.toast(message)

            self.app.defer(done)

        threading.Thread(target=work, daemon=True).start()

    def _open_root(self) -> None:
        try:
            os.startfile(str(paths.ROOT))  # noqa: S606
        except OSError:
            self.app.toast("打不开项目目录")
