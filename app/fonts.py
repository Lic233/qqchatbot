"""字体加载：把 MiSans 随程序发布，不要求用户先在系统里安装。

Qt 用 QFontDatabase.addApplicationFont 注册后，样式表里写 "MiSans" 就能命中；
源码运行读 app/assets/fonts/，打包运行读 PyInstaller 解包目录下的 assets/fonts/。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

FAMILY = "MiSans"
FALLBACK = "Microsoft YaHei UI"


def _candidates() -> list[Path]:
    """按优先级给出可能的字体目录：源码、PyInstaller 解包目录、exe 同级。"""
    here = Path(__file__).resolve().parent / "assets" / "fonts"
    if not getattr(sys, "frozen", False):
        return [here]
    base = Path(sys.executable).resolve().parent
    paths: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        paths.append(Path(meipass) / "assets" / "fonts")
    paths.append(base / "_internal" / "assets" / "fonts")
    paths.append(base / "assets" / "fonts")
    return paths


def font_dir() -> Path:
    for path in _candidates():
        if path.is_dir():
            return path
    return _candidates()[0]


def install() -> str:
    """注册随包的字体，返回可用的字体族名（没找到就退回系统字体）。"""
    try:
        from PySide6.QtGui import QFontDatabase
    except Exception:  # noqa: BLE001 - 没有 Qt 时调用方自己会崩，这里不挡路
        return FALLBACK

    directory = font_dir()
    if not directory.is_dir():
        _debug(f"字体目录不存在：{directory}")
        return FALLBACK

    families: list[str] = []
    files: list[str] = []
    for path in sorted(directory.glob("*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id < 0:
            continue
        files.append(path.name)
        for family in QFontDatabase.applicationFontFamilies(font_id):
            if family not in families:
                families.append(family)

    if FAMILY in families:
        _debug(f"已加载 {files} → {FAMILY}（{directory}）")
        return FAMILY
    _debug(f"已加载 {files}，但没有 {FAMILY}，实际族名 {families}")
    return families[0] if families else FALLBACK


def apply_to_application(application) -> str:
    """注册字体并设成应用的默认字体。

    小字号下默认的 full hinting 会把笔画强行对齐到整像素，同一个字横竖粗细
    会跳变（看着"有粗有细"）。改用 no hinting + 抗锯齿，笔画宽度就均匀了。
    """
    from PySide6.QtGui import QFont

    from . import theme

    family = install()
    font = QFont(family)
    font.setPixelSize(theme.FONT_BODY)
    font.setHintingPreference(QFont.PreferNoHinting)
    font.setStyleStrategy(QFont.PreferAntialias)
    application.setFont(font)
    return family


def _debug(message: str) -> None:
    """排查字体用：设了 QQBOT_FONT_DEBUG=1 才写日志。"""
    if not os.getenv("QQBOT_FONT_DEBUG", "").strip():
        return
    try:
        from . import paths

        with (paths.DATA_DIR / "font-debug.log").open("a", encoding="utf-8") as handle:
            handle.write(message + "\n")
    except OSError:
        pass
