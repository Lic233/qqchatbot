#!/usr/bin/env python3
"""QQBot 控制台入口。

双击这个文件（或打包后的 QQBot.exe）就能看到界面；机器人本体仍然是 official_bot.py。

两种用法：
    pythonw qqbot_gui.py            打开界面（不带黑框，推荐）
    python  qqbot_gui.py --run-bot  只跑机器人本体（打包后内部用，也可以手工调）

命令行那套照旧可用，跟控制台互不影响：
    python official_bot.py --selftest / --check / （直接启动）
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if not getattr(sys, "frozen", False):
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def _ensure_streams() -> None:
    """打包成 windowed exe 后，stdout 是 PyInstaller 自己建的，编码跟系统走
    （中文机器就是 GBK），会把 PYTHONIOENCODING 盖掉，界面读出来全是乱码。
    这里把继承来的管道句柄重新包一层 UTF-8。"""
    import io

    for name, fd in (("stdout", 1), ("stderr", 2)):
        current = getattr(sys, name, None)
        encoding = (getattr(current, "encoding", "") or "").lower().replace("-", "")
        if encoding == "utf8":
            continue
        try:
            raw = os.fdopen(os.dup(fd), "wb", buffering=0)
        except OSError:
            if current is None:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            continue
        setattr(
            sys, name,
            io.TextIOWrapper(
                raw, encoding="utf-8", errors="replace",
                line_buffering=True, write_through=True,
            ),
        )


def _portable_env() -> None:
    """打包后直接跑 --run-bot 时没人给环境变量，配置目录会落到 _internal/ 里。
    这里补上默认值，指到 exe 旁边。"""
    if not getattr(sys, "frozen", False):
        return
    base = Path(sys.executable).resolve().parent
    os.environ.setdefault("QQCHATBOT_CONFIG_DIR", str(base / "config"))
    os.environ.setdefault("QQCHATBOT_DATA_DIR", str(base / "data"))


def _run_bot(argv: list[str]) -> int:
    """机器人本体：源码模式跑 official_bot.py，打包模式跑同一个 exe 的这条分支。"""
    _ensure_streams()
    _portable_env()
    from official_bot import main as bot_main

    sys.argv = [sys.argv[0], *argv]
    return bot_main()


def main() -> int:
    if "--run-bot" in sys.argv[1:]:
        argv = [item for item in sys.argv[1:] if item != "--run-bot"]
        return _run_bot(argv)

    from app.main import main as gui_main

    return gui_main()


if __name__ == "__main__":
    raise SystemExit(main())
