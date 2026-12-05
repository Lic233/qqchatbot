"""自绘标题栏：左上角放应用名，右上角三个窗口按钮，整条都能拖动窗口。

NapCat Desktop 那种没有系统标题栏的做法。缩放交给主窗口的 WM_NCHITTEST，
所以这里只负责「拖」和三个按钮。
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QWidget

from .. import __version__, theme
from .widgets import app_pixmap

TITLEBAR_HEIGHT = 46


class WindowButton(QAbstractButton):
    """最小化 / 最大化 / 关闭：手绘图标，悬停才铺底，关闭键悬停变主色。"""

    def __init__(self, parent, kind: str):
        super().__init__(parent)
        self._kind = kind
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(QSize(34, 34))
        self.setObjectName("winClose" if kind == "close" else "winButton")
        self.setToolTip({"min": "最小化", "max": "最大化", "close": "关闭"}[kind])

    def set_kind(self, kind: str) -> None:
        self._kind = kind
        self.setToolTip("还原" if kind == "restore" else "最大化")
        self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        if self._hover:
            if self._kind == "close":
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(theme.ACCENT))
            else:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#f3e8e1"))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)

        color = "#ffffff" if (self._hover and self._kind == "close") else theme.MUTED
        pen = QPen(QColor(color), 1.4)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        c = QRectF(self.rect()).center()
        if self._kind == "min":
            painter.drawLine(c.x() - 5, c.y(), c.x() + 5, c.y())
        elif self._kind == "max":
            painter.drawRoundedRect(QRectF(c.x() - 4.5, c.y() - 4.5, 9, 9), 2, 2)
        elif self._kind == "restore":
            painter.drawRoundedRect(QRectF(c.x() - 4.5, c.y() - 5.5, 8, 8), 2, 2)
            painter.drawRoundedRect(QRectF(c.x() - 2.5, c.y() - 2.5, 8, 8), 2, 2)
        else:  # close
            painter.drawLine(c.x() - 4.5, c.y() - 4.5, c.x() + 4.5, c.y() + 4.5)
            painter.drawLine(c.x() + 4.5, c.y() - 4.5, c.x() - 4.5, c.y() + 4.5)


class TitleBar(QWidget):
    """窗口顶栏：能拖、能双击最大化，右侧三个按钮。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("titlebar")
        self.setFixedHeight(TITLEBAR_HEIGHT)

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 0, 10, 0)
        row.setSpacing(9)

        logo = QLabel(self)
        logo.setPixmap(app_pixmap(22))
        logo.setFixedSize(22, 22)
        row.addWidget(logo, 0, Qt.AlignVCenter)

        name = QLabel("QQBot 控制台", self)
        name.setObjectName("windowTitle")
        row.addWidget(name, 0, Qt.AlignVCenter)

        version = QLabel(f"v{__version__}", self)
        version.setObjectName("windowTitle")
        version.setStyleSheet(f"color: {theme.DIM};")
        row.addWidget(version, 0, Qt.AlignVCenter)

        row.addStretch(1)

        self.min_button = WindowButton(self, "min")
        self.max_button = WindowButton(self, "max")
        self.close_button = WindowButton(self, "close")
        self.min_button.clicked.connect(self._minimize)
        self.max_button.clicked.connect(self._toggle_max)
        self.close_button.clicked.connect(self._close)
        for button in (self.min_button, self.max_button, self.close_button):
            row.addWidget(button, 0, Qt.AlignVCenter)

    # -- 交互 -------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._toggle_max()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    # -- 槽 ---------------------------------------------------------------

    def _minimize(self) -> None:
        self.window().showMinimized()

    def _toggle_max(self) -> None:
        window = self.window()
        if window.isMaximized():
            window.showNormal()
            self.max_button.set_kind("max")
        else:
            window.showMaximized()
            self.max_button.set_kind("restore")
        self.max_button.update()

    def _close(self) -> None:
        self.window().close()
