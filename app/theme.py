"""「奶油」主题：配色、字阶、状态色、Qt 样式表。

只放常量与样式串，不放逻辑。界面里所有颜色都从这里取，改配色只改这一个文件。

设计语言参照 NapCat Desktop：
- 表面：奶油纸底 + 纯白卡片，卡片靠极淡的描边和柔和投影浮起来，不用深色分割线。
- 主色：珊瑚橙（#E85220）。它承担「可操作/强调」的全部语义，别拿去当状态色。
- 次要色：樱花粉只做图形的第二笔（图表、次要徽标），不铺大面积。
- 按钮：圆角 10px 的方药丸，靠填充分四级：primary 实心主色 / ghost 白底描边 /
  danger 悬停泛红 / link 纯文字。
- 字体：全局 MiSans（含日志），字阶见下方 FONT_*。
"""
from __future__ import annotations

# ---- 表面 ---------------------------------------------------------------
BG = "#faf7f2"            # 奶油纸底
SIDEBAR = "#fbf1f1"       # 左侧图标栏：淡粉
CARD = "#ffffff"
CARD_HOVER = "#fff8f4"
FIELD = "#fdf9f6"         # 输入框底：比卡片再暖一点
BORDER = "#f1e7e0"
BORDER_STRONG = "#e6d5cb"
ACCENT_SOFT = "#ffede7"   # 主色淡染，做徽标/选中底
PANEL_SOFT = "#fbf6f2"    # 次级留白块

# ---- 文字 ---------------------------------------------------------------
TEXT = "#221d1b"
MUTED = "#7a706c"
DIM = "#a69b95"

# ---- 按钮 ---------------------------------------------------------------
# 主色（珊瑚橙）：实心，不用渐变
ACCENT = "#e85220"
ACCENT_HOVER = "#f4683a"
ACCENT_PRESS = "#c94313"
ACCENT_INK = "#ffffff"    # 主色底上的字色

# 次级按钮：白底 + 暖描边
BTN_BG = "#ffffff"
BTN_BG_HOVER = "#fdf3ee"
BTN_PRESS = "#f9e9e2"
BTN_BG_DISABLED = "#f8f4f1"
BTN_BORDER = "#edddd4"
BTN_BORDER_HOVER = "#f0bfa9"
BTN_BORDER_FOCUS = ACCENT
BTN_BORDER_DISABLED = "#f2eae5"
BTN_LINK_DISABLED = "#c9beb8"

# 停止按钮（危险操作）：平时和次级按钮一样，悬停才泛红
DANGER_BG_HOVER = "#fdeceb"
DANGER_BORDER_HOVER = "#f3c2bb"
DANGER_TEXT_HOVER = "#c3372b"

# ---- 开关 ---------------------------------------------------------------
SWITCH_OFF = "#e6dcd7"
SWITCH_OFF_HOVER = "#d9cdc7"
SWITCH_OFF_DISABLED = "#efe8e4"
# 禁用但仍是「开」：留一点主色，不然整排灰掉分不出开关状态
SWITCH_ON_DISABLED = "#f1bda9"
SWITCH_THUMB = "#ffffff"
SWITCH_THUMB_DISABLED = "#fbf6f3"

# ---- 状态 ---------------------------------------------------------------
GREEN = "#12a150"
GREEN_HOVER = "#0e8a43"
GREEN_DARK = "#e8f7ef"
RED = "#d9463c"
RED_HOVER = "#e86055"
AMBER = "#d97706"
BLUE = "#2f7fe0"
PURPLE = "#8b5cf6"
CYAN = "#0ea5a5"
PINK = "#ef7ba8"

# 弹窗里的破坏性确认按钮：不等悬停，平时就是红字红边
DANGER_TEXT_QSS = (
    f"QPushButton {{ color: {RED}; border: 1px solid {DANGER_BORDER_HOVER};"
    f" background: {CARD}; }}"
    f"QPushButton:hover {{ color: #ffffff; background: {RED};"
    f" border: 1px solid {RED}; }}"
)

# 状态 → 颜色 / 文案 / 说明
STATE_STYLE = {
    "idle": (MUTED, "待命"),
    "starting": (AMBER, "启动中"),
    "online": (GREEN, "在线"),
    "reconnecting": (AMBER, "重连中"),
    "stopping": (AMBER, "停止中"),
    "stopped": (MUTED, "已停止"),
    "failed": (RED, "运行异常"),
}

STATE_DESCRIPTION = {
    "idle": "还没启动。点右侧的「启动」，机器人马上上岗。",
    "starting": "正在连接 QQ 网关，通常几秒内就好。",
    "online": "连接正常，正在接收并处理群消息。",
    "reconnecting": "连接断了一下，正在自动重连，不用管它。",
    "stopping": "正在保存数据并安全退出，稍等一下。",
    "stopped": "已经停了。配置和数据都还在，随时可以再启动。",
    "failed": "机器人异常退出了，去「日志」页看看原因。",
}

# 过渡状态：状态灯会呼吸闪烁
STATE_BUSY = frozenset({"starting", "reconnecting", "stopping"})

# ---- 字体 ---------------------------------------------------------------
# MiSans 随程序发布（app/assets/fonts），不要求系统里装过；没加载上就退回雅黑。
SANS = "MiSans"
FALLBACK = "Microsoft YaHei UI"
FONT_STACK = f'"{SANS}", "{FALLBACK}", sans-serif'
# 日志、凭据这类文本也统一走 MiSans；真要等宽改这一行。
MONO = "MiSans"

# 字阶（px）
FONT_TINY = 10
FONT_SMALL = 11
FONT_BODY = 13
FONT_MONO = 12        # 辅助文字、状态文字
FONT_LOG = 14         # 日志正文：比正文再大一档，长时间盯屏更省眼

# 圆角
RADIUS_CARD = 16
RADIUS_BTN = 10
RADIUS_FIELD = 10
RADIUS_PILL = 18      # 36px 高的药丸，圆角取一半

# 投影：卡片浮起来一点点，靠它代替深色底的分割感
SHADOW_COLOR = "#12000000"


# --------------------------------------------------------------------------
# 样式表
# --------------------------------------------------------------------------

STYLESHEET = f"""
QWidget {{
    color: {TEXT};
    font-family: {FONT_STACK};
    font-size: {FONT_BODY}px;
}}
QMainWindow, QWidget#root, QWidget#shell, QDialog {{
    background: {BG};
}}
QWidget#page {{
    background: transparent;
}}
QWidget#titlebar {{
    background: {BG};
}}
QFrame#rail {{
    background: {SIDEBAR};
    border: none;
    border-radius: 18px;
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}

QFrame#card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_CARD}px;
}}
QFrame#panel {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_CARD - 2}px;
}}
QFrame#soft {{
    background: {PANEL_SOFT};
    border: none;
    border-radius: 12px;
}}
QFrame#softCard {{
    background: {PANEL_SOFT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_CARD}px;
}}
QFrame#pill {{
    border: 1px solid transparent;
    border-radius: {RADIUS_PILL}px;
}}
QFrame#divider {{
    background: {BORDER};
    border: none;
}}

QLabel#title {{
    font-size: 22px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#subtitle {{
    color: {MUTED};
    font-size: {FONT_BODY}px;
}}
QLabel#section {{
    font-size: 14px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#hint, QLabel#dim {{
    color: {DIM};
    font-size: {FONT_MONO}px;
}}
QLabel#muted {{
    color: {MUTED};
    font-size: {FONT_BODY}px;
}}
QLabel#fieldLabel {{
    color: {MUTED};
    font-size: {FONT_MONO}px;
    font-weight: 600;
}}
QLabel#metricLabel {{
    color: {MUTED};
    font-size: {FONT_MONO}px;
}}
QLabel#metricValue {{
    font-size: 30px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#heroName {{
    font-size: 24px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#aboutName {{
    font-size: 22px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#chip {{
    color: {MUTED};
    font-size: {FONT_SMALL}px;
}}
QLabel#toast {{
    background: #2b2422;
    color: #fff6f1;
    border: 1px solid #2b2422;
    border-radius: {RADIUS_PILL}px;
    padding: 10px 20px;
    font-size: {FONT_BODY}px;
    font-weight: 600;
}}
QLabel#windowTitle {{
    color: {DIM};
    font-size: {FONT_MONO}px;
}}

/* ---- 按钮：圆角方药丸，min-height 在代码里给到 36px ---- */
QPushButton {{
    border: 1px solid {BTN_BORDER};
    border-radius: {RADIUS_BTN}px;
    padding: 7px 16px;
    font-size: {FONT_BODY}px;
    background: {BTN_BG};
    color: {TEXT};
}}
QPushButton:hover {{
    background: {BTN_BG_HOVER};
    border: 1px solid {BTN_BORDER_HOVER};
}}
QPushButton:pressed {{
    background: {BTN_PRESS};
    border: 1px solid {BTN_BORDER_HOVER};
}}
QPushButton:focus {{
    outline: none;
}}
QPushButton:disabled {{
    background: {BTN_BG_DISABLED};
    color: {DIM};
    border: 1px solid {BTN_BORDER_DISABLED};
}}

/* 主按钮：实心主色 */
QPushButton#primary {{
    background: {ACCENT};
    color: {ACCENT_INK};
    border: 1px solid {ACCENT};
    font-weight: 600;
    padding: 8px 20px;
}}
QPushButton#primary:hover {{
    background: {ACCENT_HOVER};
    border: 1px solid {ACCENT_HOVER};
}}
QPushButton#primary:pressed {{
    background: {ACCENT_PRESS};
    border: 1px solid {ACCENT_PRESS};
}}
QPushButton#primary:focus {{
    border: 1px solid {ACCENT_PRESS};
}}
QPushButton#primary:disabled {{
    background: {BTN_BG_DISABLED};
    color: {DIM};
    border: 1px solid {BTN_BORDER_DISABLED};
}}

/* 次级按钮：白底描边 */
QPushButton#ghost {{
    background: {BTN_BG};
    border: 1px solid {BTN_BORDER};
    color: {TEXT};
}}
QPushButton#ghost:hover {{
    background: {BTN_BG_HOVER};
    border: 1px solid {BTN_BORDER_HOVER};
    color: {ACCENT};
}}
QPushButton#ghost:pressed {{
    background: {BTN_PRESS};
    border: 1px solid {BTN_BORDER_HOVER};
}}
QPushButton#ghost:focus {{
    border: 1px solid {ACCENT};
}}
QPushButton#ghost:disabled {{
    background: {BTN_BG_DISABLED};
    border: 1px solid {BTN_BORDER_DISABLED};
    color: {DIM};
}}

/* 停止按钮：悬停泛红 */
QPushButton#danger {{
    background: {BTN_BG};
    border: 1px solid {BTN_BORDER};
    color: {TEXT};
}}
QPushButton#danger:hover {{
    background: {DANGER_BG_HOVER};
    border: 1px solid {DANGER_BORDER_HOVER};
    color: {DANGER_TEXT_HOVER};
}}
QPushButton#danger:pressed {{
    background: {DANGER_BG_HOVER};
    border: 1px solid {DANGER_BORDER_HOVER};
    color: {DANGER_TEXT_HOVER};
}}
QPushButton#danger:focus {{
    border: 1px solid {DANGER_BORDER_HOVER};
}}
QPushButton#danger:disabled {{
    background: {BTN_BG_DISABLED};
    border: 1px solid {BTN_BORDER_DISABLED};
    color: {DIM};
}}

/* 文字按钮：平时透明，悬停才铺一层主色淡染 */
QPushButton#link {{
    background: transparent;
    border: 1px solid transparent;
    color: {ACCENT};
    padding: 5px 10px;
    font-size: {FONT_MONO}px;
}}
QPushButton#link:hover {{
    background: {ACCENT_SOFT};
    border: 1px solid transparent;
    color: {ACCENT_HOVER};
}}
QPushButton#link:pressed {{
    background: {ACCENT_SOFT};
    color: {ACCENT_PRESS};
}}
QPushButton#link:focus {{
    border: 1px solid {ACCENT};
}}
QPushButton#link:disabled {{
    background: transparent;
    color: {BTN_LINK_DISABLED};
}}

/* 窗口控制按钮：无边框，悬停才铺底；关闭键悬停变主色 */
QPushButton#winButton {{
    background: transparent;
    border: none;
    border-radius: 8px;
    color: {MUTED};
    padding: 0;
    font-size: 14px;
}}
QPushButton#winButton:hover {{
    background: #f2e7e1;
    color: {TEXT};
}}
QPushButton#winClose:hover {{
    background: {ACCENT};
    color: #ffffff;
}}

QLineEdit {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_FIELD}px;
    padding: 7px 12px;
    color: {TEXT};
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
    min-height: 22px;
}}
QLineEdit:hover {{
    border: 1px solid {BORDER_STRONG};
}}
QLineEdit:focus {{
    background: {CARD};
    border: 1px solid {ACCENT};
}}

QPlainTextEdit, QTextEdit {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 10px 12px;
    color: {TEXT};
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
    font-family: {FONT_STACK};
    font-size: {FONT_LOG}px;
}}
QPlainTextEdit:focus, QTextEdit:focus {{
    border: 1px solid {BORDER_STRONG};
    background: {CARD};
}}
QTextEdit#persona {{
    font-family: {FONT_STACK};
    font-size: {FONT_BODY + 1}px;
}}
QPlainTextEdit#log {{
    background: {PANEL_SOFT};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 12px 14px;
    font-size: {FONT_LOG - 1}px;
}}
QPlainTextEdit#log:focus {{
    background: {PANEL_SOFT};
    border: 1px solid {BORDER};
}}

QCheckBox {{
    color: {MUTED};
    font-size: {FONT_BODY}px;
    spacing: 8px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #e3d6ce;
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #d3c3b9;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #e3d6ce;
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QToolTip {{
    background: #2b2422;
    color: #fff6f1;
    border: none;
    border-radius: 8px;
    padding: 6px 10px;
}}
QMessageBox {{
    background: {CARD};
}}
QMessageBox QLabel {{
    font-size: {FONT_BODY + 1}px;
    min-width: 320px;
}}
/* 弹出菜单用雅黑：QSS 的字体比 setFont 优先，所以只能在这里覆盖 */
QMenu {{
    background: {CARD};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
    padding: 6px;
    font-family: "Microsoft YaHei", {FONT_STACK};
    font-size: {FONT_BODY}px;
}}
QMenu::item {{
    padding: 6px 22px;
    border-radius: 8px;
}}
QMenu::item:selected {{
    background: {ACCENT_SOFT};
    color: {TEXT};
}}
"""


def tint(color: str, alpha: int) -> str:
    """把 '#rrggbb' 变成带透明度的 '#aarrggbb'，给淡染底色这类用。"""
    alpha = max(0, min(255, int(alpha)))
    return f"#{alpha:02x}{color.lstrip('#').lower()}"
