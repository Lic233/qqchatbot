#!/usr/bin/env python3
"""界面冒烟测试：建窗口 → 逐个页面切换 → 模拟拖拽 → 截图。

用 Qt 的 offscreen 平台会没有原生窗口，所以正常起窗口，只把结果显示到日志和 PNG。
用法：py -3.12 tools/ui_smoketest.py
产出：logs/ui_smoke.log、logs/ui-shot-<page>.png
"""
from __future__ import annotations

import os
import queue
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ["QQBOT_CONSOLE_NO_AUTOSTART"] = "1"

from PySide6.QtWidgets import QApplication  # noqa: E402

from app import fonts, theme  # noqa: E402

LOG = open(ROOT / "logs" / "ui_smoke.log", "w", encoding="utf-8", buffering=1)


def log(*args):
    print(*args, file=LOG)


class FakeRunner:
    running = False
    state = "idle"
    history = ("[10:00:00] 控制台自检启动", "[10:00:01] 网关连接成功")

    def snapshot(self):
        return {
            "state": "idle", "running": False, "messages": 128, "groups": 6,
            "ai_calls": 42, "errors": 0, "bot_name": "测试机器人",
            "connected_at": time.time() - 3600,
        }

    def start(self):
        return True

    def stop(self):
        return True

    def restart(self):
        return True

    def check_credentials(self):
        return True, "凭据有效"

    def run_selftest(self):
        return True, "自检通过"


def pump(app, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)


def main() -> int:
    application = QApplication(sys.argv)
    family = fonts.apply_to_application(application)
    application.setStyleSheet(theme.STYLESHEET)
    log(f"字体：注册结果 {family}")

    from app.ui.app import ConsoleApp

    window = ConsoleApp(FakeRunner(), queue.Queue())
    window._ask_save_config = lambda: "discard"  # 测试里别弹模态框
    window.show()
    pump(application, 1.0)

    ok = True

    def check(name, passed, detail=""):
        nonlocal ok
        ok = ok and passed
        log(f"[{'PASS' if passed else 'FAIL'}] {name}  {detail}")

    from PySide6.QtGui import QFontInfo

    applied = QFontInfo(window.overview_page.name_label.font()).family()
    lbl = window.overview_page.name_label
    log(f"   实际命中字体：{applied}（测量文本宽度 {lbl.fontMetrics().horizontalAdvance('QQBot 控制台')}px）")
    check("MiSans 已生效", applied == "MiSans", applied)
    check("窗口已显示", window.isVisible(), f"{window.width()}x{window.height()}")
    check("四个页面都在栈里", window.stack.count() == 4, f"count={window.stack.count()}")
    check("托盘状态", True, f"available={window.tray.available}")

    # ---- 逐个切页 + 截图 ---------------------------------------------
    for key in ("overview", "logs", "config", "about"):
        window.show_page(key)
        pump(application, 0.45)
        page = window.pages[key]
        check(f"页面 {key} 已加载", window.stack.currentWidget() is page)
        shot = ROOT / "logs" / f"ui-shot-{key}.png"
        window.grab().save(str(shot))
        log(f"       截图 {shot.name}  {shot.stat().st_size // 1024}KB")

    # ---- 拖拽伸缩性能 -------------------------------------------------
    window.show_page("overview")
    pump(application, 0.3)
    for _ in range(3):
        window.resize(1140, 850)
        application.processEvents()

    samples = []
    steps = 60
    start = time.perf_counter()
    for i in range(steps):
        t0 = time.perf_counter()
        window.resize(1140 - i * 2, 850 - i)
        window.repaint()  # 强制同步重绘，等价于拖拽时那一次呈现
        application.processEvents()
        samples.append((time.perf_counter() - t0) * 1000)
    total = (time.perf_counter() - start) * 1000
    samples.sort()
    median = samples[len(samples) // 2]
    p90 = samples[int(len(samples) * 0.9)]
    log("")
    log(f"拖拽 {steps} 步：平均 {total/steps:.2f}ms/步  中位 {median:.2f}ms  "
        f"P90 {p90:.2f}ms  最差 {samples[-1]:.2f}ms")
    check("单步耗时 < 40ms（约 25fps 以上）", median < 40, f"中位 {median:.2f}ms")

    # ---- 开关交互 -----------------------------------------------------
    window.show_page("config")
    pump(application, 0.3)

    from PySide6.QtWidgets import QScrollArea

    scroll = window.config_page.findChild(QScrollArea)
    if scroll is not None:
        bar = scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        pump(application, 0.35)
        window.grab().save(str(ROOT / "logs" / "ui-shot-switches.png"))
        log(f"       开关数量 {len(window.config_page.switches)}，"
            f"分组 {len(window.store_groups())}" if hasattr(window, "store_groups")
            else f"       开关数量 {len(window.config_page.switches)}")
    switch = next(iter(window.config_page.switches.values()))
    before = switch.isChecked()
    switch.click()
    pump(application, 0.25)
    after = switch.isChecked()
    check("功能开关可切换", before != after, f"{before} → {after}")
    switch.click()  # 切回去，别给后面的用例留下脏状态
    pump(application, 0.2)

    # ---- 未保存提示 ---------------------------------------------------
    page = window.config_page
    check("没改动时不算脏", not page.is_dirty())
    original_persona = page.persona_box.toPlainText()
    page.persona_box.setPlainText(original_persona + chr(10) + "临时改动")
    pump(application, 0.2)
    check("改了人设算脏", page.is_dirty())

    window._ask_save_config = lambda: "cancel"
    window.show_page("logs")
    pump(application, 0.3)
    check("选「取消」就留在配置页", window.stack.currentWidget() is page)

    window._ask_save_config = lambda: "discard"
    window.show_page("logs")
    pump(application, 0.3)
    check("选「不保存」可以切走", window.stack.currentWidget() is window.logs_page)

    page.persona_box.setPlainText(original_persona)
    pump(application, 0.2)
    check("改回原样就不算脏了", not page.is_dirty())
    window.show_page("config")
    pump(application, 0.2)

    # ---- 日志与状态更新 -----------------------------------------------
    for i in range(30):
        window._dispatch("line", f"[12:00:{i:02d}] 收到第 {i} 条群消息，已回复")
    window._dispatch("state", {"state": "online", "running": True,
                               "messages": 256, "groups": 9, "ai_calls": 88,
                               "errors": 1, "bot_name": "在线机器人",
                               "connected_at": time.time() - 120})
    pump(application, 0.3)
    log_text = window.logs_page.textbox.toPlainText()
    check("日志页收到 30 行", log_text.count("收到第") == 30,
          f"当前 {log_text.count('收到第')} 行")
    check("状态灯切到在线", window.status_label.text() == "在线",
          window.status_label.text())

    # 机器人跑起来后，功能开关必须锁住
    first = next(iter(window.config_page.switches.values()))
    check("运行时开关被锁住", not first.isEnabled())
    window.show_page("config")
    pump(application, 0.3)
    from PySide6.QtWidgets import QScrollArea as _Scroll

    _scroll = window.config_page.findChild(_Scroll)
    if _scroll is not None:
        _bar = _scroll.verticalScrollBar()
        _bar.setValue(min(560, _bar.maximum()))
        pump(application, 0.2)
        window.grab().save(str(ROOT / "logs" / "ui-shot-locked.png"))
    window.show_page("overview")
    pump(application, 0.2)
    before_lock = first.isChecked()
    first.click()
    check("锁住时点不动开关", first.isChecked() == before_lock)

    window._dispatch("state", {"state": "stopped", "running": False,
                               "messages": 0, "groups": 0, "ai_calls": 0,
                               "errors": 0})
    pump(application, 0.3)
    check("停止后开关解锁", first.isEnabled())
    window.grab().save(str(ROOT / "logs" / "ui-shot-online.png"))

    # 带内容的日志页，专门用来看日志字体/字号
    window.show_page("logs")
    pump(application, 0.4)
    window.grab().save(str(ROOT / "logs" / "ui-shot-logs-live.png"))

    # ---- 关窗收托盘 ---------------------------------------------------
    window.show_page("config")
    pump(application, 0.2)

    window.tray.stop()
    window._quitting = True
    window.close()
    log("")
    log("结果：" + ("全部通过" if ok else "有失败项"))
    LOG.close()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
