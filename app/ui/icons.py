"""矢量图标：用 QPainter 现画，不依赖任何图片文件。

四个导航图标都画在 24×24 的网格上：1.8px 圆头描边、不填充，
和药丸按钮、圆角卡片是同一种「圆润」语气。换配色时只需换颜色参数。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap

GRID = 24.0
STROKE = 1.8

_CACHE: dict[tuple[str, str, int], QPixmap] = {}


def _path(name: str) -> QPainterPath:
    path = QPainterPath()
    if name == "overview":
        # 房子
        path.moveTo(3.5, 11.5)
        path.lineTo(12, 4)
        path.lineTo(20.5, 11.5)
        path.moveTo(5.5, 10)
        path.lineTo(5.5, 20)
        path.lineTo(18.5, 20)
        path.lineTo(18.5, 10)
    elif name == "logs":
        # 一页纸 + 三行字
        path.addRoundedRect(QRectF(4.5, 3.5, 15, 17), 3, 3)
        for y, end in ((9, 15.5), (12.5, 15.5), (16, 12.5)):
            path.moveTo(8.5, y)
            path.lineTo(end, y)
    elif name == "config":
        # 三根滑杆
        for y, knob in ((6.5, 15), (12, 8.5), (17.5, 16.5)):
            path.moveTo(4, y)
            path.lineTo(knob - 3.4, y)
            path.moveTo(knob + 3.4, y)
            path.lineTo(20, y)
            path.addEllipse(QPointF(knob, y), 2.3, 2.3)
    elif name == "about":
        path.addEllipse(QPointF(12, 12), 8.2, 8.2)
        path.moveTo(12, 11.6)
        path.lineTo(12, 16.2)
        path.addEllipse(QPointF(12, 8.3), 0.2, 0.2)
    return path


def icon_pixmap(name: str, color: str = "#ffffff", size: int = 20) -> QPixmap:
    key = (name, color, size)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    app = QGuiApplication.instance()
    ratio = 1.0
    if app is not None:
        screen = app.primaryScreen()
        ratio = screen.devicePixelRatio() if screen is not None else 1.0
    pixmap = QPixmap(int(round(size * ratio)), int(round(size * ratio)))
    pixmap.fill(Qt.transparent)
    pixmap.setDevicePixelRatio(ratio)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    scale = size / GRID
    painter.scale(scale, scale)
    pen = QPen(QColor(color), STROKE / scale)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawPath(_path(name))
    painter.end()

    _CACHE[key] = pixmap
    return pixmap


def nav_icon(name: str, color: str = "#ffffff", size: int = 20) -> QIcon:
    return QIcon(icon_pixmap(name, color, size))


def clear_cache() -> None:
    _CACHE.clear()
