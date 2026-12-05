"""界面公用小部件：卡片、页头、数字卡、状态灯、按钮、开关、浮层提示。

Qt 版：所有控件都是原生控件，布局在 C++ 侧完成，拉伸窗口时不会像
canvas 方案那样逐个重绘，所以这里不需要任何节流。
"""
from __future__ import annotations

import io

from PySide6.QtCore import (
    QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
    QVariantAnimation, Signal,
)
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QFrame, QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .. import theme
from .icons import icon_pixmap

# --------------------------------------------------------------------------
# 图片
# --------------------------------------------------------------------------

_PIXMAP_CACHE: dict[tuple[int, float], QPixmap] = {}


def app_pixmap(size: int = 32) -> QPixmap:
    """按设备像素比出图：高分屏上图标才不会糊。"""
    ratio = 1.0
    app = QGuiApplication.instance()
    if app is not None:
        screen = app.primaryScreen()
        if screen is not None:
            ratio = max(1.0, float(screen.devicePixelRatio()))

    key = (size, round(ratio, 2))
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached

    from ..icon import build_icon

    buffer = io.BytesIO()
    build_icon(int(round(size * ratio))).save(buffer, format="PNG")
    pixmap = QPixmap()
    pixmap.loadFromData(buffer.getvalue())
    pixmap.setDevicePixelRatio(ratio)
    _PIXMAP_CACHE[key] = pixmap
    return pixmap


def app_icon(size: int = 64):
    from PySide6.QtGui import QIcon

    return QIcon(app_pixmap(size))


# --------------------------------------------------------------------------
# 布局助手
# --------------------------------------------------------------------------


def vbox(widget, margins=(0, 0, 0, 0), spacing: int = 0) -> QVBoxLayout:
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def hbox(widget, margins=(0, 0, 0, 0), spacing: int = 0) -> QHBoxLayout:
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def scroll_wrap(content: QWidget) -> QScrollArea:
    """把一个页面塞进无边框滚动区：窗口太矮时出滚动条，而不是把内容裁掉。"""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setWidget(content)
    return scroll


def chip(parent, text: str) -> QLabel:
    """小药丸标签：放 AppID、PID 这类元信息。"""
    label = QLabel(text, parent)
    label.setObjectName("chip")
    label.setStyleSheet(
        f"QLabel#chip {{ background: {theme.CARD};"
        f" border: 1px solid {theme.tint(theme.ACCENT, 40)};"
        f" border-radius: 10px; padding: 2px 9px; color: {theme.ACCENT}; }}"
    )
    return label


def soft_shadow(widget, blur: int = 18, dy: int = 4, alpha: int = 20) -> None:
    """奶油底上的柔和投影：暖色调 + 极低透明度，够浮起来就行，别做成阴影板。"""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    color = QColor(120, 80, 55)
    color.setAlpha(alpha)
    effect.setColor(color)
    widget.setGraphicsEffect(effect)


def badge(parent, text: str, color: str = theme.ACCENT) -> QLabel:
    """卡片右上角那种浅底小徽标，例如「干活中 36%」。"""
    label = QLabel(text, parent)
    label.setStyleSheet(
        f"background: {theme.tint(color, 22)}; color: {color};"
        f" border-radius: 9px; padding: 2px 9px; font-size: {theme.FONT_MONO}px;"
        " font-weight: 600;"
    )
    return label


# --------------------------------------------------------------------------
# 容器
# --------------------------------------------------------------------------


class Card(QFrame):
    """白色圆角卡片。内容统一加到 .body 上，别在卡片上再建第二个布局。"""

    def __init__(self, parent=None, padding=0, spacing: int = 0,
                 vertical: bool = True, shadow: bool = True):
        super().__init__(parent)
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        builder = vbox if vertical else hbox
        self.body = builder(
            self, (padding, padding, padding, padding), spacing
        )
        if shadow:
            soft_shadow(self)

    def content(self, margins=None, spacing: int | None = None):
        """拿到卡片的内容布局，顺手调边距/间距。"""
        if margins is not None:
            self.body.setContentsMargins(*margins)
        if spacing is not None:
            self.body.setSpacing(spacing)
        return self.body


class PageHeader(QWidget):
    """统一的页面标题区：小字眉题 + 大标题 + 说明，右侧可放状态或操作。"""

    def __init__(self, parent, title: str, subtitle: str, eyebrow: str = ""):
        super().__init__(parent)
        self.row = hbox(self, spacing=12)

        text = QWidget(self)
        column = vbox(text, spacing=3)
        if eyebrow:
            kicker = QLabel(eyebrow, text)
            kicker.setObjectName("eyebrow")
            font = QFont(kicker.font())
            font.setPixelSize(theme.FONT_TINY)
            font.setWeight(QFont.DemiBold)
            font.setLetterSpacing(QFont.AbsoluteSpacing, 2.4)
            kicker.setFont(font)
            kicker.setStyleSheet(f"color: {theme.ACCENT};")
            column.addWidget(kicker)
            column.addSpacing(2)
        name = QLabel(title, text)
        name.setObjectName("title")
        sub = QLabel(subtitle, text)
        sub.setObjectName("subtitle")
        sub.setWordWrap(True)
        column.addWidget(name)
        column.addWidget(sub)

        self.row.addWidget(text, 1)
        self.row.addStretch(0)

    def add_right(self, widget) -> None:
        self.row.addWidget(widget, 0, Qt.AlignVCenter)


class SectionTitle(QWidget):
    def __init__(self, parent, text: str, hint: str = ""):
        super().__init__(parent)
        row = hbox(self, spacing=10)
        title = QLabel(text, self)
        title.setObjectName("section")
        row.addWidget(title)
        if hint:
            note = QLabel(hint, self)
            note.setObjectName("hint")
            row.addWidget(note)
        row.addStretch(1)


class ElideLabel(QLabel):
    """单行路径标签：放不下就中间打省略号，悬停看全文，点一下复制完整内容。

    不用 wordWrap：换行标签放进滚动区后，sizeHint 会按一个很窄的宽度去算高度，
    把每一行撑出大片空白。
    """

    clicked = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full_text = text
        self.setText(text)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self._refresh_tip()

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self.setText(text)
        self._refresh_tip()
        self.update()

    def _refresh_tip(self) -> None:
        self.setToolTip(f"点击复制：{self._full_text}" if self._full_text else "")

    def sizeHint(self) -> QSize:
        # 高度按字体行高算，宽度交给布局（横向策略是 Ignored，可以任意缩）
        return QSize(120, self.fontMetrics().height() + 4)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        metrics = self.fontMetrics()
        text = metrics.elidedText(self._full_text, Qt.ElideMiddle, self.width())
        painter.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, text)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            QApplication.clipboard().setText(self._full_text)
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)


class MetricCard(Card):
    """指标卡：浅色图标块 + 小标题、醒目数字和一行解释。"""

    def __init__(self, parent, label: str, value: str = "0", hint: str = "",
                 accent: str = theme.BLUE):
        super().__init__(parent, padding=18, spacing=4)
        self.setMinimumHeight(124)

        head = QWidget(self)
        head_row = hbox(head, spacing=9)

        tile = QFrame(head)
        tile.setFixedSize(26, 26)
        tile.setStyleSheet(
            f"background: {theme.tint(accent, 20)}; border-radius: 9px;"
        )
        tile_row = hbox(tile, spacing=0)
        tile_row.setAlignment(Qt.AlignCenter)
        dot = QFrame(tile)
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background: {accent}; border-radius: 4px;")
        tile_row.addWidget(dot)

        name = QLabel(label, self)
        name.setObjectName("metricLabel")
        head_row.addWidget(tile, 0, Qt.AlignVCenter)
        head_row.addWidget(name)
        head_row.addStretch(1)
        self.body.addWidget(head)

        self.body.addSpacing(8)
        self.value_label = QLabel(value, self)
        self.value_label.setObjectName("metricValue")
        self.body.addWidget(self.value_label)

        self.hint_label = QLabel(hint, self)
        self.hint_label.setObjectName("dim")
        self.hint_label.setVisible(bool(hint))
        self.body.addWidget(self.hint_label)
        self.body.addStretch(1)

    def set_value(self, value: str, hint: str | None = None) -> None:
        self.value_label.setText(value)
        if hint is not None:
            self.hint_label.setText(hint)
            self.hint_label.setVisible(bool(hint))

    def set_value_color(self, color: str) -> None:
        self.value_label.setStyleSheet(f"color: {color};")


class StatusDot(QWidget):
    """状态灯：一个圆点，过渡状态（启动中/重连中）会呼吸。"""

    PULSE_MS = 1300

    def __init__(self, parent=None, color: str = theme.DIM, size: int = 10):
        super().__init__(parent)
        self._color = QColor(color)
        self._phase = 0.0
        self.setFixedSize(size, size)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(self.PULSE_MS)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_phase)

    def set(self, color: str, pulse: bool = False) -> None:
        self._color = QColor(color)
        if pulse and self._anim.state() != QVariantAnimation.Running:
            self._anim.start()
        elif not pulse and self._anim.state() == QVariantAnimation.Running:
            self._anim.stop()
            self._phase = 0.0
        self.update()

    def _on_phase(self, value) -> None:
        self._phase = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        radius = self.width() / 2 - 1
        center = QRectF(self.rect()).center()

        if self._phase > 0:
            halo = QColor(self._color)
            halo.setAlphaF(0.45 * (1 - self._phase))
            painter.setPen(Qt.NoPen)
            painter.setBrush(halo)
            spread = radius + radius * 1.6 * self._phase
            painter.drawEllipse(center, spread, spread)

        core = QColor(self._color)
        painter.setBrush(core)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, radius, radius)


class StatusPill(QFrame):
    """状态药丸：呼吸灯 + 一句话，底色跟着状态淡淡染一层。"""

    def __init__(self, parent, text: str = "待命", color: str = theme.DIM):
        super().__init__(parent)
        self.setObjectName("pill")
        row = hbox(self, (14, 9, 16, 9), 9)
        self.dot = StatusDot(self, color, 10)
        self.label = QLabel(text, self)
        row.addWidget(self.dot, 0, Qt.AlignVCenter)
        row.addWidget(self.label, 0, Qt.AlignVCenter)
        self.set(text, color)

    def set(self, text: str, color: str, pulse: bool = False) -> None:
        self.setStyleSheet(
            f"QFrame#pill {{ background: {theme.tint(color, 38)};"
            f" border: 1px solid {theme.tint(color, 96)};"
            f" border-radius: {theme.RADIUS_PILL}px; }}"
        )
        self.dot.set(color, pulse)
        self.label.setText(text)
        self.label.setStyleSheet(
            f"color: {color}; font-size: {theme.FONT_BODY}px; font-weight: 600;"
        )


# --------------------------------------------------------------------------
# 按钮
# --------------------------------------------------------------------------


def _button(parent, text: str, slot, kind: str, width: int | None = None) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(kind)
    button.setCursor(Qt.PointingHandCursor)
    if kind in {"primary", "ghost", "danger"}:
        button.setMinimumHeight(36)
    if width:
        button.setFixedWidth(width)
    if slot is not None:
        button.clicked.connect(lambda _checked=False: slot())
    return button


class PrimaryButton(QPushButton):
    """主按钮：底下垫一层极淡的主色影子，禁用时自动收掉（否则会被当成可点）。"""

    def __init__(self, parent=None, text: str = ""):
        super().__init__(text, parent)
        self.setObjectName("primary")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(36)
        self._glow = QGraphicsDropShadowEffect(self)
        self._glow.setBlurRadius(16)
        self._glow.setOffset(0, 3)
        glow = QColor(theme.ACCENT)
        glow.setAlpha(60)
        self._glow.setColor(glow)
        self.setGraphicsEffect(self._glow)

    def setEnabled(self, enabled: bool) -> None:
        super().setEnabled(enabled)
        effect = getattr(self, "_glow", None)
        if effect is not None:
            effect.setEnabled(bool(enabled))


def primary_button(parent, text: str, slot=None, width: int | None = None) -> QPushButton:
    button = PrimaryButton(parent, text)
    if width:
        button.setFixedWidth(width)
    if slot is not None:
        button.clicked.connect(lambda _checked=False: slot())
    return button


def ghost_button(parent, text: str, slot=None, width: int | None = None) -> QPushButton:
    return _button(parent, text, slot, "ghost", width)


def danger_button(parent, text: str, slot=None, width: int | None = None) -> QPushButton:
    """停止、清空这类带破坏性的操作：悬停泛红。"""
    return _button(parent, text, slot, "danger", width)


def link_button(parent, text: str, slot=None) -> QPushButton:
    button = _button(parent, text, slot, "link")
    button.setMinimumHeight(28)
    return button


class RailButton(QAbstractButton):
    """左侧图标栏的一格：图标在上、小字在下，选中时左边亮起一条主色竖条。

    选中态照 NapCat Desktop 的做法：不给整格铺底色，只在最左侧画一根 3px 的
    主色短条，图标和文字跟着变成主色，安静但一眼能看出在哪一页。
    仍然继承 QAbstractButton，QButtonGroup 的互斥逻辑照常生效。
    """

    WIDTH = 74
    HEIGHT = 58

    def __init__(self, parent, key: str, label: str, slot=None):
        super().__init__(parent)
        self._key = key
        self._label = label
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setToolTip(label)
        self._hover = False
        if slot is not None:
            self.clicked.connect(lambda _checked=False: slot())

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
        checked = self.isChecked()

        if self._hover and not checked:
            painter.setBrush(QColor("#fdf5f2"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(
                QRectF(self.rect()).adjusted(9, 3, -9, -3), 12, 12
            )

        color = theme.ACCENT if checked else "#b3a59e"
        icon = icon_pixmap(self._key, color, 21)
        ratio = icon.devicePixelRatio()
        w = icon.width() / ratio
        h = icon.height() / ratio
        painter.drawPixmap(
            QRectF((self.width() - w) / 2, 11, w, h), icon,
            QRectF(0, 0, icon.width(), icon.height()),
        )

        if checked:
            painter.setBrush(QColor(theme.ACCENT))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(7, self.height() / 2 - 12, 3, 24), 1.5, 1.5)

        font = QFont(self.font())
        font.setPixelSize(theme.FONT_TINY + 1)
        font.setWeight(QFont.DemiBold if checked else QFont.Normal)
        painter.setFont(font)
        painter.setPen(QColor(theme.ACCENT if checked else "#a89b94"))
        painter.drawText(
            QRectF(0, 36, self.width(), 18), Qt.AlignCenter, self._label
        )


def nav_button(parent, key: str, label: str, slot=None) -> RailButton:
    """左侧导航按钮：图标 + 小字，选中后图标和文字一起变成主色。"""
    return RailButton(parent, key, label, slot)


# --------------------------------------------------------------------------
# 开关
# --------------------------------------------------------------------------


class Switch(QAbstractButton):
    """iOS 风格的开关：轨道 + 滑块，切换时滑动一下。

    QSS 只能给 indicator 铺一块色，画不出滑块，所以这里自己画：
    4 个状态（开/关 × 常态/悬停）+ 禁用，颜色都从 theme 取。
    """

    WIDTH = 44
    HEIGHT = 24
    MARGIN = 3

    def __init__(self, parent=None, checked: bool = False):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self._pos = 1.0 if checked else 0.0
        self._hover = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_value)
        self.toggled.connect(self._animate)

    # -- 状态 -------------------------------------------------------------

    def sizeHint(self) -> QSize:
        return QSize(self.WIDTH, self.HEIGHT)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def _on_value(self, value) -> None:
        self._pos = float(value)
        self.update()

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    # -- 绘制 -------------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        enabled = self.isEnabled()
        checked = self.isChecked()
        radius = self.HEIGHT / 2
        track = QRectF(0, 0, self.WIDTH, self.HEIGHT)

        if not enabled:
            track_color = QColor(
                theme.SWITCH_ON_DISABLED if checked else theme.SWITCH_OFF_DISABLED
            )
        elif checked:
            track_color = QColor(theme.ACCENT_HOVER if self._hover else theme.ACCENT)
        else:
            track_color = QColor(
                theme.SWITCH_OFF_HOVER if self._hover else theme.SWITCH_OFF
            )

        painter.setPen(Qt.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, radius, radius)

        # 一圈极淡的内描边，让轨道在浅色底上有边界
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 14), 1))
        painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

        diameter = self.HEIGHT - 2 * self.MARGIN
        x = self.MARGIN + (self.WIDTH - 2 * self.MARGIN - diameter) * self._pos
        thumb = QRectF(x, self.MARGIN, diameter, diameter)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawEllipse(thumb.adjusted(0, 1.2, 0, 1.6))

        if not enabled:
            thumb_color = QColor(
                "#fff6f2" if checked else theme.SWITCH_THUMB_DISABLED
            )
        else:
            thumb_color = QColor("#ffffff" if checked else theme.SWITCH_THUMB)
        painter.setBrush(thumb_color)
        painter.drawEllipse(thumb)

        if self.hasFocus():
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(theme.ACCENT), 1))
            painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class ClickableLabel(QLabel):
    """点一下就能触发的说明文字，配合开关用。"""

    clicked = Signal()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------
# 浮层提示
# --------------------------------------------------------------------------


class Toast(QLabel):
    """底部飘一句就消失的提示，不打断操作。样式在 theme 的 QLabel#toast 里。"""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignCenter)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(180)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self._fade.finished.connect(self._on_fade_finished)

    def show_text(self, text: str, ms: int = 2600) -> None:
        self.setText(text)
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._timer.start(ms)

    def _fade_out(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        # 淡出结束才真正隐藏，淡入结束什么都不用做
        if self._effect.opacity() <= 0.01:
            self.hide()

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 28
        self.move(max(0, x), max(0, y))

    def reposition(self) -> None:
        if self.isVisible():
            self._reposition()
