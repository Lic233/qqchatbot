"""概览页：状态一眼可见，启停一键操作，底下带一小段最近日志。"""
from __future__ import annotations

import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from .. import paths, store, theme
from .logview import LogView
from .widgets import (
    Card, MetricCard, PageHeader, StatusPill, chip, danger_button,
    ghost_button, hbox, link_button, primary_button, scroll_wrap, vbox,
)

RECENT_LOG_LINES = 50
# 内存里多留一倍，滚出去的还能翻回来（视图本身只保留 100 行）
RECENT_BUFFER_LINES = RECENT_LOG_LINES * 2


def _uptime_text(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds} 秒"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} 分钟"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} 小时 {minutes} 分"
    days, hours = divmod(hours, 24)
    return f"{days} 天 {hours} 小时"


class OverviewPage(QWidget):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.setObjectName("page")
        self.app = app
        self.snapshot: dict[str, object] = {"state": "idle"}
        self._recent: list[str] = []

        outer = vbox(self)
        inner = QWidget(self)
        inner.setObjectName("page")
        column = vbox(inner, (0, 0, 6, 4), 0)
        outer.addWidget(scroll_wrap(inner))

        # ---- 页面标题 --------------------------------------------------
        header = PageHeader(
            inner, "运行概览",
            "机器人跑得怎么样、今天干了多少活，这一页看全", "DASHBOARD",
        )
        column.addWidget(header)
        column.addSpacing(16)

        # ---- 状态卡：一眼看到机器人是谁、在干嘛，右边直接操作 ----------
        hero = Card(inner, padding=0, vertical=False, shadow=False)
        hero.setObjectName("softCard")   # 和日志区同一个底色，不再是纯白
        hero_row = hero.content((26, 22, 24, 22), 18)

        info = QWidget(hero)
        info_column = vbox(info, spacing=7)

        name_row = QWidget(info)
        name_row_layout = hbox(name_row, spacing=10)
        self.name_label = QLabel("QQ 机器人", name_row)
        self.name_label.setObjectName("heroName")
        self.status_pill = StatusPill(name_row, "待命", theme.DIM)
        name_row_layout.addWidget(self.name_label, 0, Qt.AlignVCenter)
        name_row_layout.addWidget(self.status_pill, 0, Qt.AlignVCenter)
        name_row_layout.addStretch(1)
        info_column.addWidget(name_row)

        self.description_label = QLabel(theme.STATE_DESCRIPTION["idle"], info)
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet(
            f"color: {theme.MUTED}; font-size: {theme.FONT_BODY}px;"
        )
        info_column.addWidget(self.description_label)

        tags = QWidget(info)
        tag_row = hbox(tags, spacing=8)
        self.appid_chip = chip(tags, "AppID 未填写")
        self.pid_chip = chip(tags, "PID —")
        self.pid_chip.setVisible(False)
        tag_row.addWidget(self.appid_chip)
        tag_row.addWidget(self.pid_chip)
        tag_row.addStretch(1)
        info_column.addWidget(tags)
        hero_row.addWidget(info, 1)

        actions = QWidget(hero)
        action_row = hbox(actions, spacing=10)
        self.start_button = primary_button(actions, "启动", self.app.start_bot, 112)
        self.stop_button = danger_button(actions, "停止", self.app.stop_bot, 92)
        self.restart_button = ghost_button(actions, "重启", self.app.restart_bot, 92)
        action_row.addWidget(self.start_button, 0, Qt.AlignVCenter)
        action_row.addWidget(self.stop_button, 0, Qt.AlignVCenter)
        action_row.addWidget(self.restart_button, 0, Qt.AlignVCenter)
        hero_row.addWidget(actions, 0, Qt.AlignVCenter)
        column.addWidget(hero)
        column.addSpacing(14)

        # ---- 今日指标 --------------------------------------------------
        metrics = QWidget(inner)
        metric_row = hbox(metrics, spacing=14)
        self.card_messages = MetricCard(
            metrics, "今日消息", "0", "收到的群消息", theme.BLUE
        )
        self.card_groups = MetricCard(
            metrics, "活跃群", "0", "今天说过话的群", theme.PURPLE
        )
        self.card_ai = MetricCard(
            metrics, "AI 回复", "0", "模型完成的回复", theme.CYAN
        )
        self.card_errors = MetricCard(
            metrics, "异常记录", "0", "一切正常", theme.RED
        )
        for card in (
            self.card_messages, self.card_groups, self.card_ai, self.card_errors
        ):
            metric_row.addWidget(card, 1)
        column.addWidget(metrics)
        column.addSpacing(14)

        # ---- 最近日志 --------------------------------------------------
        recent = Card(inner, padding=0)
        recent_column = recent.content((20, 14, 20, 18), 10)

        title_bar = QWidget(recent)
        title_row = hbox(title_bar, spacing=10)
        title = QLabel("最近日志", title_bar)
        title.setObjectName("section")
        hint = QLabel(f"最新 {RECENT_LOG_LINES} 行", title_bar)
        hint.setObjectName("hint")
        title_row.addWidget(title)
        title_row.addWidget(hint)
        title_row.addStretch(1)
        title_row.addWidget(link_button(title_bar, "打开日志目录", self._open_logs))
        title_row.addWidget(
            link_button(title_bar, "查看全部日志 →", lambda: self.app.show_page("logs"))
        )
        recent_column.addWidget(title_bar)

        self.recent_box = LogView(
            recent, max_lines=RECENT_LOG_LINES,
            empty_text="还没有日志。机器人一启动，这里就会开始滚动。",
        )
        # 固定高度：不然 50 行会把卡片撑高，底部留白被吃掉
        self.recent_box.setFixedHeight(264)
        recent_column.addWidget(self.recent_box, 1)
        column.addWidget(recent, 1)

    # -- 外部调用 ---------------------------------------------------------

    def update_snapshot(self, snapshot: dict[str, object]) -> None:
        self.snapshot = snapshot
        state = str(snapshot.get("state") or "idle")
        color, label = theme.STATE_STYLE.get(state, theme.STATE_STYLE["idle"])

        pill_text = label
        connected_at = snapshot.get("connected_at")
        if state == "online" and connected_at:
            pill_text = f"{label} · 已运行 {_uptime_text(time.time() - float(connected_at))}"
        elif state == "failed":
            code = snapshot.get("last_exit")
            pill_text = f"{label} · 退出码 {code}" if code is not None else label
        self.status_pill.set(pill_text, color, state in theme.STATE_BUSY)

        name = str(snapshot.get("bot_name") or "").strip() or "QQ 机器人"
        self.name_label.setText(name)
        description_color = (
            color if state in {"online", "failed", "reconnecting"} else theme.MUTED
        )
        self.description_label.setText(
            theme.STATE_DESCRIPTION.get(state, theme.STATE_DESCRIPTION["idle"])
        )
        self.description_label.setStyleSheet(
            f"color: {description_color}; font-size: {theme.FONT_BODY}px;"
        )

        pid = snapshot.get("pid")
        appid = store.mask(store.read_credential("appid"))
        self.appid_chip.setText(f"AppID  {appid}" if appid else "AppID 未填写")
        self.pid_chip.setText(f"PID  {pid}")
        self.pid_chip.setVisible(bool(pid))

        self.card_messages.set_value(str(snapshot.get("messages", 0)))
        self.card_groups.set_value(str(snapshot.get("groups", 0)))
        self.card_ai.set_value(str(snapshot.get("ai_calls", 0)))
        errors = int(snapshot.get("errors", 0) or 0)
        self.card_errors.set_value(
            str(errors), "一切正常" if not errors else "有几条异常，建议翻翻日志"
        )
        self.card_errors.set_value_color(theme.RED if errors else theme.TEXT)

        running = bool(snapshot.get("running"))
        busy = bool(snapshot.get("busy")) or state in {"starting", "stopping"}
        action = str(snapshot.get("action") or "")
        can_start = not running and not busy
        can_operate = running and not busy and state not in {"starting", "stopping"}

        self.start_button.setEnabled(can_start)
        self.start_button.setText(
            "启动中…"
            if action == "start" or (state == "starting" and action != "restart")
            else "启动"
        )
        self.stop_button.setEnabled(can_operate)
        self.stop_button.setText(
            "停止中…" if action == "stop" or state == "stopping" else "停止"
        )
        self.restart_button.setEnabled(can_operate)
        self.restart_button.setText("重启中…" if action == "restart" else "重启")

    def refresh_uptime(self) -> None:
        """每秒只刷新在线时长，避免重绘整个页面。"""
        snapshot = self.snapshot or {}
        if str(snapshot.get("state")) != "online":
            return
        connected_at = snapshot.get("connected_at")
        if not connected_at:
            return
        color, label = theme.STATE_STYLE["online"]
        self.status_pill.set(
            f"{label} · 已运行 {_uptime_text(time.time() - float(connected_at))}",
            color,
        )

    def append_log(self, text: str) -> None:
        self._recent.append(text)
        if len(self._recent) > RECENT_BUFFER_LINES:
            self._recent = self._recent[-RECENT_BUFFER_LINES:]
        self.recent_box.append_line(text)

    def load_history(self, lines) -> None:
        self._recent = []
        history = list(lines)[-RECENT_LOG_LINES:]
        if not history:
            self._show_empty()
            return
        for text in history:
            self._recent.append(text)
        self.recent_box.set_lines(history)

    # -- 内部 -------------------------------------------------------------

    def _show_empty(self) -> None:
        self._recent = []
        self.recent_box.show_empty()

    def _open_logs(self) -> None:
        try:
            os.startfile(str(paths.LOG_DIR))  # noqa: S606
        except OSError:
            self.app.toast("打不开日志目录")
