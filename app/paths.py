"""路径：源码运行和打包成 exe 之后都能找到 config/、data/、logs/。

打包后 __file__ 指向 PyInstaller 的临时解压目录（每次启动都不一样），
所以冻结状态下一律以 exe 自己的位置为根，配置和存档才会跟着 exe 走。
"""
from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


ROOT = app_root()
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "bot.log"
BOT_SCRIPT = ROOT / "official_bot.py"
SETTINGS_FILE = CONFIG_DIR / "console.json"

for _directory in (CONFIG_DIR, DATA_DIR, LOG_DIR):
    _directory.mkdir(parents=True, exist_ok=True)


def bot_command(*extra: str) -> list[str]:
    """怎么把机器人拉起来。

    源码运行：python official_bot.py
    打包运行：exe --run-bot（同一个 exe 里带着 official_bot，不用外部 Python）
    """
    if getattr(sys, "frozen", False):
        return [sys.executable, "--run-bot", *extra]
    return [sys.executable, str(BOT_SCRIPT), *extra]


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))
