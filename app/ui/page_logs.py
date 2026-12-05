"""日志页：实时滚动、按级别上色、可暂停/过滤/清屏。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QWidget

from .. import paths, theme
from .logview import LogView, TS_RE, severity  # noqa: F401 - TS_RE/severity 供概览页复用
from .widgets import (
    Card, ClickableLabel, Switch, danger_button, ghost_button, hbox, link_button, vbox,
)

MAX_LINES = 1200


class LogPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.paused = False
        self.pending: list[str] = []
        self.keyword = ""

        column = vbox(self, spacing=12)

        toolbar = Card(self, padding=0)
        bar = toolbar.content((20, 14, 20, 14), 12)

        # ---- 第一行：标题 + 操作 -------------------------------------
        top = QWidget(toolbar)
        top_row = hbox(top, spacing=12)
        heading = QLabel("运行日志", top)
        heading.setObjectName("section")
        self.status_label = QLabel("", top)
        self.status_label.setObjectName("dim")
        top_row.addWidget(heading)
        top_row.addSpacing(2)
        top_row.addWidget(self.status_label)
        top_row.addStretch(1)

        autoscroll_box = QWidget(top)
        autoscroll_row = hbox(autoscroll_box, spacing=10)
        self.autoscroll = Switch(autoscroll_box, checked=True)
        self.autoscroll.toggled.connect(self._on_autoscroll)
        autoscroll_label = ClickableLabel("自动滚动", autoscroll_box)
        autoscroll_label.setObjectName("muted")
        autoscroll_label.clicked.connect(self.autoscroll.toggle)
        autoscroll_row.addWidget(self.autoscroll, 0, Qt.AlignVCenter)
        autoscroll_row.addWidget(autoscroll_label, 0, Qt.AlignVCenter)
        top_row.addWidget(autoscroll_box, 0, Qt.AlignVCenter)

        self.pause_button = ghost_button(top, "暂停", self.toggle_pause, 76)
        top_row.addWidget(self.pause_button)
        clear_button = danger_button(top, "清空", self.clear, 76)
        top_row.addWidget(clear_button)
        top_row.addWidget(link_button(top, "打开日志文件", self.open_log_file))
        bar.addWidget(top)

        # ---- 第二行：筛选 ---------------------------------------------
        filter_row = QWidget(toolbar)
        line = hbox(filter_row, spacing=10)
        label = QLabel("只看包含", filter_row)
        label.setObjectName("muted")
        self.filter_entry = QLineEdit(filter_row)
        self.filter_entry.setPlaceholderText("输入关键字后回车，例如：网关、AI、失败")
        self.filter_entry.setMinimumHeight(36)
        self.filter_entry.setClearButtonEnabled(True)
        self.filter_entry.returnPressed.connect(self.apply_filter)
        self.filter_entry.textChanged.connect(self._on_filter_text)
        apply_button = ghost_button(filter_row, "筛选", self.apply_filter, 72)
        self.reset_button = link_button(filter_row, "清空筛选", self.clear_filter)
        self.reset_button.setVisible(False)
        line.addWidget(label)
        line.addWidget(self.filter_entry, 1)
        line.addWidget(apply_button)
        line.addWidget(self.reset_button)
        bar.addWidget(filter_row)

        column.addWidget(toolbar)

        # ---- 正文 -----------------------------------------------------
        self.textbox = LogView(
            self, max_lines=MAX_LINES,
            empty_text="还没有日志输出。启动机器人后，这里会实时滚动显示。",
        )
        column.addWidget(self.textbox, 1)

        self._refresh_status()

    # -- 外部调用 ---------------------------------------------------------

    def append(self, text: str) -> None:
        if self.paused:
            self.pending.append(text)
            if len(self.pending) > 2000:
                self.pending = self.pending[-2000:]
            self._refresh_status()
            return
        if self.keyword and self.keyword not in text:
            return
        self._insert(text)

    def append_many(self, lines) -> None:
        for text in lines:
            self.append(text)

    def append_plain(self, text: str) -> None:
        self.append(text)

    # -- 交互 -------------------------------------------------------------

    def _on_autoscroll(self, checked: bool) -> None:
        self.textbox.autoscroll = checked
        if checked:
            self.textbox.scroll_to_end()

    def _on_filter_text(self, text: str) -> None:
        # 输入框清空时顺手把筛选也撤掉，不用再点一次「清空筛选」
        if not text.strip() and self.keyword:
            self.clear_filter()

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self.pause_button.setText("继续" if self.paused else "暂停")
        if not self.paused and self.pending:
            buffered = self.pending
            self.pending = []
            for text in buffered[-400:]:
                if not self.keyword or self.keyword in text:
                    self._insert(text)
        self._refresh_status()

    def clear(self) -> None:
        self.pending.clear()
        self.textbox.clear_all()
        self._refresh_status()

    def apply_filter(self) -> None:
        self.keyword = self.filter_entry.text().strip()
        # 无论设置还是清空筛选，都从完整历史重放；否则清空后只会显示之后的新日志。
        self._replay()

    def clear_filter(self) -> None:
        self.filter_entry.blockSignals(True)
        self.filter_entry.clear()
        self.filter_entry.blockSignals(False)
        self.apply_filter()

    def _replay(self) -> None:
        app = self.window()
        history = getattr(getattr(app, "runner", None), "history", None)
        self.textbox.clear_all()
        if history:
            self.textbox.set_lines(
                [text for text in list(history) if not self.keyword or self.keyword in text]
            )
        self._refresh_status()

    def open_log_file(self) -> None:
        path = paths.LOG_FILE if paths.LOG_FILE.exists() else paths.LOG_DIR
        try:
            os.startfile(str(path))  # noqa: S606 - Windows 上打开文件/目录
        except OSError:
            app = self.window()
            toast = getattr(app, "toast", None)
            if toast:
                toast("打不开日志文件")

    # -- 内部 -------------------------------------------------------------

    def _insert(self, text: str) -> None:
        self.textbox.append_line(text)

    def _refresh_status(self) -> None:
        self.reset_button.setVisible(bool(self.keyword))
        if self.paused:
            self.status_label.setText(f"已暂停 · 期间新增 {len(self.pending)} 行待显示")
            self.status_label.setStyleSheet(f"color: {theme.AMBER};")
            return
        if self.keyword:
            self.status_label.setText(f"只显示包含「{self.keyword}」的行")
            self.status_label.setStyleSheet(f"color: {theme.ACCENT};")
            return
        self.status_label.setText(f"实时滚动中 · 最多保留 {MAX_LINES} 行")
        self.status_label.setStyleSheet(f"color: {theme.DIM};")
