"""日志显示：级别判定 + 带颜色的只读文本视图。

tkinter 版靠 Text 的 tag 上色，行数还得自己删；Qt 的 QPlainTextEdit 有
setMaximumBlockCount，超出的行由它自己回收，插入几千行也不会拖慢。
"""
from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QFrame, QPlainTextEdit

from .. import theme

TS_RE = re.compile(r"^\[(\d{1,2}:\d{2}:\d{2})\]\s?")

ERROR_WORDS = ("失败", "Traceback", "异常", "错误")
WARN_WORDS = ("警告", "超时", "断开", "重连")
OK_WORDS = ("已就绪", "会话已恢复", "鉴权成功")

COLORS = {
    "ts": theme.DIM,
    "text": "#4a423f",
    "err": theme.RED,
    "warn": theme.AMBER,
    "ok": theme.GREEN,
    "ai": theme.BLUE,
    "empty": theme.DIM,
}


def severity(line: str) -> str:
    if any(word in line for word in ERROR_WORDS):
        return "err"
    if any(word in line for word in WARN_WORDS):
        return "warn"
    if any(word in line for word in OK_WORDS):
        return "ok"
    if "[AI]" in line or "[搜索]" in line:
        return "ai"
    return "text"


# 兼容旧名字
_severity = severity


def line_html(line: str) -> str:
    """把一行日志渲染成带颜色的 HTML 片段。"""
    match = TS_RE.match(line)
    kind = severity(line)
    if match:
        stamp = html.escape(match.group(1))
        body = html.escape(line[match.end():])
        return (
            f'<span style="color:{COLORS["ts"]}">{stamp}  </span>'
            f'<span style="color:{COLORS[kind]}">{body}</span>'
        )
    return f'<span style="color:{COLORS[kind]}">{html.escape(line)}</span>'


class LogView(QPlainTextEdit):
    """只读日志视图：限行、按级别上色、可选自动滚动。"""

    def __init__(self, parent=None, max_lines: int = 1200,
                 empty_text: str = "", placeholder: str = ""):
        super().__init__(parent)
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setMaximumBlockCount(max_lines)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWordWrapMode(_word_wrap())
        self.setPlaceholderText(placeholder)
        self.autoscroll = True
        self._empty_text = empty_text
        self._has_content = False
        if empty_text:
            self.show_empty()

    # -- 内容 -------------------------------------------------------------

    def show_empty(self) -> None:
        self.clear()
        self._has_content = False
        if self._empty_text:
            self.appendHtml(
                f'<span style="color:{COLORS["empty"]}">'
                f'{html.escape(self._empty_text)}</span>'
            )

    def append_line(self, line: str) -> None:
        if not self._has_content and self._empty_text:
            # 第一条真实日志进来时，把占位文案顶掉
            self.clear()
        self._has_content = True
        self.appendHtml(line_html(line))
        if self.autoscroll:
            self.scroll_to_end()

    def append_plain(self, line: str) -> None:
        self.append_line(line)

    def set_lines(self, lines) -> None:
        self.clear()
        self._has_content = False
        for line in lines:
            self._has_content = True
            self.appendHtml(line_html(line))
        if self.autoscroll:
            self.scroll_to_end()

    def scroll_to_end(self) -> None:
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.setTextCursor(cursor)
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())

    def text(self) -> str:
        return self.toPlainText()

    def clear_all(self) -> None:
        self.clear()
        self._has_content = False


def _word_wrap():
    from PySide6.QtGui import QTextOption

    return QTextOption.WrapAtWordBoundaryOrAnywhere
