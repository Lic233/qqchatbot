"""程序图标：优先用 assets/icon.png，缺图时退回代码画的占位图标。

同一份资源负责三处：窗口与托盘图标（QIcon/QPixmap）、打包用的 .ico。
源码运行读 app/assets/icon.png；打包运行读 PyInstaller 解包目录下的 assets/icon.png。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

from . import theme

ASSET_NAME = "icon.png"


def _candidates() -> list[Path]:
    """按优先级给出可能的图标位置：源码、PyInstaller 解包目录、exe 同级。"""
    here = Path(__file__).resolve().parent / "assets" / ASSET_NAME
    if not getattr(sys, "frozen", False):
        return [here]
    base = Path(sys.executable).resolve().parent
    paths: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        paths.append(Path(meipass) / "assets" / ASSET_NAME)
    paths.append(base / "_internal" / "assets" / ASSET_NAME)
    paths.append(base / "assets" / ASSET_NAME)
    return paths


def asset_path() -> Path:
    for path in _candidates():
        if path.is_file():
            return path
    return _candidates()[0]


def _fallback(size: int = 256) -> Image.Image:
    """没有图片资源时的占位图标：深底圆角方块 + 绿色对话气泡。"""
    canvas = max(size, 256)
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    scale = canvas / 256

    def box(values):
        return tuple(int(value * scale) for value in values)

    draw.rounded_rectangle(box((8, 8, 248, 248)), radius=int(56 * scale),
                           fill=theme.CARD)
    draw.rounded_rectangle(box((8, 8, 248, 248)), radius=int(56 * scale),
                           outline=theme.BORDER, width=max(1, int(4 * scale)))

    bubble = box((48, 58, 208, 178))
    draw.rounded_rectangle(bubble, radius=int(40 * scale), fill=theme.GREEN)
    draw.polygon(
        [box((86, 168)), box((86, 206)), box((124, 174))], fill=theme.GREEN
    )
    for cx in (96, 128, 160):
        draw.ellipse(
            box((cx - 9, 110, cx + 9, 126)), fill=theme.CARD
        )
    if size != canvas:
        image = image.resize((size, size), Image.LANCZOS)
    return image


def build_icon(size: int = 256) -> Image.Image:
    """返回 size×size 的图标；图片资源读不到就用占位图标顶上。"""
    image: Image.Image | None = None
    try:
        with Image.open(asset_path()) as source:
            image = source.convert("RGBA")
    except (OSError, ValueError):
        image = None
    if image is None:
        return _fallback(size)
    if image.size != (size, size):
        image = image.resize((size, size), Image.LANCZOS)
    return image


def save_ico(path: Path) -> Path:
    """写一个多尺寸 .ico，Windows 的任务栏和 exe 都用得上。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    build_icon(256).save(path, format="ICO", sizes=sizes)
    return path
