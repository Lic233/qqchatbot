"""配置页：凭据、AI key、人设、功能开关。

原则：只碰 config/ 里的文件，不碰代码。
凭据/开关是启动时读的，改完标「重启生效」；人设每次请求都重读，改完即时生效。

版式约定：输入框标签放在输入框上方；功能开关放在行尾（手机设置那种排法）。
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel, QLineEdit, QScrollArea, QTextEdit, QVBoxLayout, QWidget,
)

from .. import paths, store, theme
from .widgets import (
    Card, ClickableLabel, Divider, PageHeader, SectionTitle, Switch, ghost_button,
    hbox, link_button, primary_button, scroll_wrap, vbox,
)


class ConfigPage(QWidget):
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.app = app

        self._original = {
            "appid": store.read_credential("appid"),
            "secret": store.read_credential("secret"),
            "deepseek": store.read_credential("deepseek"),
        }
        self._original_persona = store.read_persona()

        outer = vbox(self)

        inner = QWidget(self)
        inner.setObjectName("page")
        self.column = vbox(inner, (0, 0, 6, 4), 14)
        outer.addWidget(scroll_wrap(inner))

        self._build_header()
        self._build_credential_card()
        self._build_ai_card()
        self._build_persona_card()
        self._build_switch_card()
        self._build_footer()
        self.column.addStretch(1)

        # 记住了"上次保存时是什么样"，用来判断有没有没保存的改动
        self._saved = self.snapshot()

    # ------------------------------------------------------------------
    # 构建
    # ------------------------------------------------------------------

    def _build_header(self) -> None:
        header = PageHeader(
            self, "功能配置",
            "凭据、AI 和玩法开关都在这里；人设保存后立即生效，其余重启机器人后生效",
            "SETTINGS",
        )
        self.column.addWidget(header)
        self.column.addSpacing(10)

    def _build_credential_card(self) -> None:
        card = Card(self, padding=0)
        body = card.content((20, 18, 20, 18), 14)

        body.addWidget(SectionTitle(card, "机器人凭据", "QQ 开放平台 → 开发设置"))

        self.appid_entry = self._field(
            card, body, "AppID", self._original["appid"], "机器人的 AppID，一串数字"
        )
        self.secret_entry = self._field(
            card, body, "AppSecret", self._original["secret"],
            "和 AppID 配对的那串密钥", secret=True,
        )

        actions = QWidget(card)
        row = hbox(actions, spacing=12)
        self.check_button = ghost_button(actions, "验证凭据", self._test_credentials, 96)
        self.check_result = QLabel("", actions)
        self.check_result.setObjectName("dim")
        row.addWidget(self.check_button)
        row.addWidget(self.check_result)
        row.addStretch(1)
        body.addWidget(actions)

        self.column.addWidget(card)

    def _build_ai_card(self) -> None:
        card = Card(self, padding=0)
        body = card.content((20, 18, 20, 18), 14)

        body.addWidget(SectionTitle(card, "AI 对话", "DeepSeek"))

        self.deepseek_entry = self._field(
            card, body, "API Key", self._original["deepseek"],
            "sk- 开头。可以不填，只是 @机器人 时不会用 AI 回复", secret=True,
        )

        actions = QWidget(card)
        row = hbox(actions, spacing=12)
        self.key_button = ghost_button(actions, "验证 Key", self._test_deepseek, 96)
        self.key_result = QLabel("", actions)
        self.key_result.setObjectName("dim")
        row.addWidget(self.key_button)
        row.addWidget(self.key_result)
        row.addStretch(1)
        body.addWidget(actions)

        self.column.addWidget(card)

    def _build_persona_card(self) -> None:
        card = Card(self, padding=0)
        body = card.content((20, 18, 20, 18), 14)

        body.addWidget(SectionTitle(card, "人设", "写在 config/persona.txt，保存后立即生效"))

        self.persona_box = QTextEdit(card)
        self.persona_box.setObjectName("persona")
        self.persona_box.setFixedHeight(200)
        self.persona_box.setPlainText(store.read_persona())
        body.addWidget(self.persona_box)

        actions = QWidget(card)
        row = hbox(actions, spacing=12)
        self.persona_result = QLabel(f"共 {len(store.read_persona())} 字", actions)
        self.persona_result.setObjectName("dim")
        row.addWidget(ghost_button(actions, "保存人设", self._save_persona, 96))
        row.addWidget(self.persona_result)
        row.addStretch(1)
        body.addWidget(actions)

        self.column.addWidget(card)

    def _build_switch_card(self) -> None:
        """按分组一张卡片一组开关：AI / 娱乐玩法 / 运行。

        机器人跑着的时候这些开关一律锁住 —— 开关是启动时以环境变量传下去的，
        运行中改只会让人以为生效了，实际要重启才起作用。
        """
        current = store.load_settings()
        self.switches: dict[str, Switch] = {}
        self._locked = False
        groups = store.SETTING_GROUPS

        for index, (group, items) in enumerate(groups):
            card = Card(self, padding=0)
            body = card.content((20, 18, 20, 12), 2)
            count = len(items)
            note = (
                f"共 {count} 项 · 改完点「保存所有改动」，下次启动机器人时生效"
                if index == 0 else f"共 {count} 项"
            )
            body.addWidget(SectionTitle(card, group, note))

            if index == 0:
                self.switch_lock_hint = QLabel(
                    "机器人正在运行。先停止它，才能改动这些开关。", card
                )
                self.switch_lock_hint.setObjectName("hint")
                self.switch_lock_hint.setStyleSheet(
                    f"color: {theme.AMBER}; font-size: {theme.FONT_BODY}px;"
                )
                self.switch_lock_hint.setVisible(False)
                body.addWidget(self.switch_lock_hint)

            for position, (key, label, _env, hint, _default) in enumerate(items):
                if position:
                    body.addWidget(Divider(card))
                body.addWidget(self._switch_row(card, key, label, hint, current))

            if index == len(groups) - 1:
                footer = QWidget(card)
                footer_row = hbox(footer, (0, 6, 0, 0))
                self.switch_result = QLabel("", footer)
                self.switch_result.setObjectName("dim")
                footer_row.addWidget(self.switch_result)
                footer_row.addStretch(1)
                body.addWidget(footer)

            self.column.addWidget(card)

    def _switch_row(self, card, key: str, label: str, hint: str,
                    current: dict[str, bool]) -> QWidget:
        line = QWidget(card)
        row = hbox(line, (0, 9, 0, 9), 16)

        box = Switch(line, checked=bool(current.get(key)))
        self.switches[key] = box

        text = QWidget(line)
        text_column = vbox(text, spacing=3)
        name = ClickableLabel(label, text)
        name.clicked.connect(lambda target=box: self._toggle_switch(target))
        note = QLabel(hint, text)
        note.setObjectName("hint")
        note.setWordWrap(True)
        text_column.addWidget(name)
        text_column.addWidget(note)

        row.addWidget(text, 1)
        row.addWidget(box, 0, Qt.AlignVCenter)
        return line

    def _toggle_switch(self, box: Switch) -> None:
        """点文字也能切开关；锁住时点了不动。"""
        if box.isEnabled():
            box.toggle()

    def set_locked(self, locked: bool) -> None:
        """机器人运行时锁住所有功能开关。"""
        if locked == self._locked:
            return
        self._locked = locked
        for box in self.switches.values():
            box.setEnabled(not locked)
        if hasattr(self, "switch_lock_hint"):
            self.switch_lock_hint.setVisible(locked)
        if locked:
            self.switch_result.setText("")
            self.switch_result.setStyleSheet("")

    def _build_footer(self) -> None:
        footer = QWidget(self)
        row = hbox(footer, (4, 8, 0, 0), 12)
        row.addWidget(primary_button(footer, "保存所有改动", self.save_all, 138))
        row.addWidget(
            ghost_button(footer, "重启机器人", self.app.restart_bot, 124)
        )
        row.addStretch(1)
        row.addWidget(link_button(footer, "打开配置目录", self._open_config_dir))
        self.column.addWidget(footer)

    # ------------------------------------------------------------------
    # 表单零件
    # ------------------------------------------------------------------

    def _field(self, card, body: QVBoxLayout, label: str, value: str, hint: str,
               secret: bool = False) -> QLineEdit:
        line = QWidget(card)
        stack = vbox(line, spacing=6)

        name = QLabel(label, line)
        name.setObjectName("fieldLabel")
        stack.addWidget(name)

        inputs = QWidget(line)
        row = hbox(inputs, spacing=10)

        entry = QLineEdit(line)
        entry.setPlaceholderText(hint)
        entry.setMinimumHeight(38)
        if secret:
            entry.setEchoMode(QLineEdit.Password)
        if value:
            entry.setText(value)
        row.addWidget(entry, 1)

        if secret:
            toggle = ghost_button(line, "显示", None, 64)
            toggle.setMinimumHeight(38)

            def flip(_checked=False, target=entry, button=toggle) -> None:
                hidden = target.echoMode() == QLineEdit.Password
                target.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
                button.setText("隐藏" if hidden else "显示")

            toggle.clicked.connect(flip)
            row.addWidget(toggle)

        stack.addWidget(inputs)
        body.addWidget(line)
        return entry

    # ------------------------------------------------------------------
    # 脏检查
    # ------------------------------------------------------------------

    def snapshot(self) -> tuple:
        """把凭据、人设、开关的当前值压成一个可比较的快照。"""
        credentials = tuple(
            entry.text().strip() for entry in (
                self.appid_entry, self.secret_entry, self.deepseek_entry
            )
        )
        persona = self.persona_box.toPlainText().rstrip("\n")
        switches = tuple(sorted(
            (key, box.isChecked()) for key, box in self.switches.items()
        ))
        return (credentials, persona, switches)

    def is_dirty(self) -> bool:
        return self.snapshot() != self._saved

    def revert_to_saved(self) -> None:
        """放弃未保存的改动：控件按磁盘上的实际值重铺一遍。

        光把 _saved 改掉是不够的 —— 控件一直活在 QStackedWidget 里不会重建，
        开关、输入框会停在改过的样子上，脏标记也会一直是脏的。
        """
        for kind, entry in (
            ("appid", self.appid_entry),
            ("secret", self.secret_entry),
            ("deepseek", self.deepseek_entry),
        ):
            entry.setText(self._original[kind])

        self.persona_box.setPlainText(self._original_persona)

        settings = store.load_settings()
        for key, box in self.switches.items():
            box.setChecked(bool(settings.get(key, box.isChecked())))

        self.persona_result.setText("")
        self.persona_result.setStyleSheet("")
        self.switch_result.setText("")
        self.switch_result.setStyleSheet("")
        self._saved = self.snapshot()

    # ------------------------------------------------------------------
    # 动作
    # ------------------------------------------------------------------

    def save_all(self) -> bool:
        """保存全部改动；返回是否成功（失败时调用方不要切页）。"""
        restart_changed = False
        persona_changed = False
        try:
            for kind, entry in (
                ("appid", self.appid_entry),
                ("secret", self.secret_entry),
                ("deepseek", self.deepseek_entry),
            ):
                value = entry.text().strip()
                if value != self._original[kind]:
                    store.write_credential(kind, value)
                    self._original[kind] = value
                    restart_changed = True

            # 机器人运行中开关是锁住的，这里干脆不写，免得把旧值又存一遍
            if not self._locked:
                settings = {key: box.isChecked() for key, box in self.switches.items()}
                if settings != store.load_settings():
                    store.save_settings(settings)
                    restart_changed = True
                    self.switch_result.setText("开关已保存，下次启动机器人时生效")
                    self.switch_result.setStyleSheet(f"color: {theme.GREEN};")

            persona = self.persona_box.toPlainText().rstrip("\n")
            persona_value = persona + "\n" if persona else ""
            if persona_value != self._original_persona:
                store.write_persona(persona_value)
                self._original_persona = persona_value
                persona_changed = True
                self.persona_result.setText(f"共 {len(persona)} 字 · 已保存，立即生效")
                self.persona_result.setStyleSheet(f"color: {theme.GREEN};")
        except OSError as error:
            self.switch_result.setText("保存失败")
            self.switch_result.setStyleSheet(f"color: {theme.RED};")
            self.app.toast(f"保存失败：{error}")
            return False

        if not restart_changed and not persona_changed:
            self.app.toast("没有需要保存的改动")
            self._saved = self.snapshot()
            return True
        if not self._locked:
            self.switch_result.setText("所有改动已保存")
            self.switch_result.setStyleSheet(f"color: {theme.GREEN};")
        if restart_changed:
            self.app.toast("已保存：人设立即生效，其余下次启动机器人时生效")
        else:
            self.app.toast("人设已保存，下一条消息就按新的人设来")
        self._saved = self.snapshot()
        self.app.on_config_saved(needs_restart=restart_changed)
        return True

    def _save_persona(self) -> None:
        text = self.persona_box.toPlainText().rstrip("\n")
        value = text + "\n" if text else ""
        try:
            store.write_persona(value)
        except OSError as error:
            self.persona_result.setText("保存失败")
            self.persona_result.setStyleSheet(f"color: {theme.RED};")
            self.app.toast(f"人设保存失败：{error}")
            return
        self._original_persona = value
        self._saved = self.snapshot()
        self.persona_result.setText(f"共 {len(text)} 字 · 已保存，立即生效")
        self.persona_result.setStyleSheet(f"color: {theme.GREEN};")
        self.app.toast("人设已保存，下一条消息就按新的人设来")

    def _test_credentials(self) -> None:
        self.check_button.setEnabled(False)
        self.check_result.setText("正在验证…")
        self.check_result.setStyleSheet(f"color: {theme.MUTED};")
        try:
            self._save_credentials_only()
        except OSError as error:
            self.check_button.setEnabled(True)
            self.check_result.setText("凭据保存失败")
            self.check_result.setStyleSheet(f"color: {theme.RED};")
            self.app.toast(f"凭据保存失败：{error}")
            return

        def work() -> None:
            ok, message = self.app.runner.check_credentials()
            self.app.defer(
                lambda: self._show_result(
                    self.check_button, self.check_result, ok, message
                )
            )

        threading.Thread(target=work, daemon=True).start()

    def _test_deepseek(self) -> None:
        key = self.deepseek_entry.text().strip()
        self.key_button.setEnabled(False)
        self.key_result.setText("正在验证…")
        self.key_result.setStyleSheet(f"color: {theme.MUTED};")
        if key != self._original["deepseek"]:
            try:
                store.write_credential("deepseek", key)
            except OSError as error:
                self.key_button.setEnabled(True)
                self.key_result.setText("Key 保存失败")
                self.key_result.setStyleSheet(f"color: {theme.RED};")
                self.app.toast(f"Key 保存失败：{error}")
                return
            self._original["deepseek"] = key

        def work() -> None:
            ok, message = store.probe_deepseek(key)
            self.app.defer(
                lambda: self._show_result(self.key_button, self.key_result, ok, message)
            )

        threading.Thread(target=work, daemon=True).start()

    def _save_credentials_only(self) -> None:
        for kind, entry in (
            ("appid", self.appid_entry),
            ("secret", self.secret_entry),
            ("deepseek", self.deepseek_entry),
        ):
            value = entry.text().strip()
            if value != self._original[kind]:
                store.write_credential(kind, value)
                self._original[kind] = value

    @staticmethod
    def _show_result(button, label, ok: bool, message: str) -> None:
        button.setEnabled(True)
        label.setText(message)
        label.setStyleSheet(f"color: {theme.GREEN if ok else theme.RED};")

    def _open_config_dir(self) -> None:
        import os

        try:
            os.startfile(str(paths.CONFIG_DIR))  # noqa: S606
        except OSError:
            self.app.toast("打不开配置目录")
