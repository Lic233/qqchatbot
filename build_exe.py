#!/usr/bin/env python3
"""打包：生成 dist/QQBot/ 一个文件夹，双击 QQBot.exe 就能用。

用法（在项目根目录）：
    py -3.12 build_exe.py

产出：
    dist/QQBot/QQBot.exe        双击启动
    dist/QQBot/_internal/       PyInstaller 的运行时，别动
    dist/QQBot/config/          配置模板（不含任何凭据）
    dist/QQBot/data/  logs/     运行时数据与日志

config/ 和 data/ 放在 exe 旁边是有意的：app/paths.py 在冻结态下用 exe 所在
目录当根，所以整个文件夹拷到别的机器，配置和存档跟着走。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import __version__ as APP_VERSION  # noqa: E402 - 先定好 ROOT 才能导入

VERSION_TUPLE = tuple(int(part) for part in (APP_VERSION.split(".") + ["0"] * 3)[:4])

BUILD = ROOT / "build" / "exe"
DIST_ROOT = ROOT / "dist"
# PyInstaller 的 --add-data 分隔符：Windows 用分号，其它平台用冒号
FONT_SEP = ";" if sys.platform == "win32" else ":"


def _dist_name() -> str:
    """--out 名字：默认 QQBot。旧版正在运行、目录被占用时换个名字先出一份。"""
    argv = sys.argv[1:]
    for index, item in enumerate(argv):
        if item == "--out" and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith("--out="):
            return item.split("=", 1)[1]
    return "QQBot"


DIST = DIST_ROOT / _dist_name()
ICON = BUILD / "app.ico"
VERSION_FILE = BUILD / "version_info.txt"

# 要随包发出去的配置模板（**绝不包含** appid/secret/api key/cookie）
CONFIG_TEMPLATES = [
    "persona.txt",
    "help.txt",
    "changelog.txt",
    "changelog_legacy.txt",
    "宠物系统.txt",
    "宠物冒险系统.txt",
    "锻造系统.txt",
    "新锻造系统.txt",
    "恶魔轮盘赌.txt",
    "mc_guess_easy.json",
    "mc_guess_hard.json",
]

VERSION_TEXT = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={VERSION_TUPLE},
    prodvers={VERSION_TUPLE},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404B0', [
        StringStruct('FileDescription', 'QQBot 控制台'),
        StringStruct('FileVersion', '{APP_VERSION}'),
        StringStruct('InternalName', 'QQBot'),
        StringStruct('OriginalFilename', 'QQBot.exe'),
        StringStruct('ProductName', 'QQBot 控制台'),
        StringStruct('ProductVersion', '{APP_VERSION}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""

README_TEXT = """QQBot 控制台 —— 使用说明

1. 双击 QQBot.exe
2. 第一次打开会停在「配置」页，填两个东西：
   · AppID / AppSecret —— 在 QQ 开放平台（q.qq.com）的机器人开发设置里
   · DeepSeek API Key —— 可不填，不填只是 @机器人 不走 AI，关键词玩法照常
   填完点「测试」确认通了，再点「全部保存」，然后点「立即重启机器人」
3. 关窗口不会退出，只是缩到右下角托盘；托盘右键可以显示面板 / 启停 / 退出

几个约定：
· 同一个机器人（AppID）只能开一份，开两份会互相踢下线
· config/ 里是你的凭据，别发给别人；data/ 是存档（抽卡、宠物、锻造、榜单）
· 整个文件夹可以整体拷走，换台电脑打开还是原来的配置和存档

排错：
· 界面起不来：删掉 data/gui-error.log 旁边的日志看原因；或在本目录开命令行
  执行 QQBot.exe --run-bot --check 看鉴权是否正常
· 想看完整日志：面板「日志」页，或直接用记事本打开 logs/bot.log
"""


def check_environment() -> None:
    if sys.version_info < (3, 10):
        sys.exit("需要 Python 3.10 以上（当前的 %s 太旧）" % sys.version.split()[0])
    try:
        import PySide6  # noqa: F401
    except Exception:  # noqa: BLE001
        sys.exit("缺 PySide6：py -3.12 -m pip install PySide6")
    try:
        import PyInstaller  # noqa: F401
    except Exception:  # noqa: BLE001
        sys.exit("缺 PyInstaller：py -3.12 -m pip install pyinstaller")


def prepare() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    VERSION_FILE.write_text(VERSION_TEXT, encoding="utf-8")

    sys.path.insert(0, str(ROOT))
    from app.icon import save_ico

    save_ico(ICON)
    print(f"[准备] 图标 {ICON}")


def run_pyinstaller() -> None:
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--windowed", "--onedir",
        "--name", DIST.name,
        "--icon", str(ICON),
        "--version-file", str(VERSION_FILE),
        "--distpath", str(DIST_ROOT),
        "--workpath", str(BUILD / "work"),
        "--specpath", str(BUILD),
        "--collect-submodules", "qqbot",
        "--hidden-import", "official_bot",
        "--hidden-import", "lyrics_line",
        # 随包字体：拷到 _internal/assets/fonts，别人机器不用装 MiSans 也能用
        "--add-data", f"{ROOT / 'app' / 'assets'}{FONT_SEP}assets",
        # Qt 只留界面用得到的模块，WebEngine / Quick / 3D 这些别塞进包里
        "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets",
        "--exclude-module", "PySide6.QtWebEngineQuick",
        "--exclude-module", "PySide6.QtQml",
        "--exclude-module", "PySide6.QtQuick",
        "--exclude-module", "PySide6.QtQuick3D",
        "--exclude-module", "PySide6.Qt3DCore",
        "--exclude-module", "PySide6.QtCharts",
        "--exclude-module", "PySide6.QtDataVisualization",
        "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtPdf",
        "--exclude-module", "PySide6.QtDesigner",
        "--exclude-module", "PySide6.QtTest",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "pytest",
        str(ROOT / "qqbot_gui.py"),
    ]
    print("[打包] " + " ".join(command[2:]))
    subprocess.run(command, cwd=ROOT, check=True)


# PyInstaller 会把 Qt 的一些可选库一起拷进来，界面只用到 Core/Gui/Widgets/Svg，
# 这些整块删掉能省 25MB 左右；opengl32sw.dll 留着，某些没显卡驱动的机器要靠它兜底。
TRIM_FILES = (
    "PySide6/Qt6Quick.dll",
    "PySide6/Qt6Qml.dll",
    "PySide6/Qt6QmlModels.dll",
    "PySide6/Qt6Pdf.dll",
    "PySide6/Qt6VirtualKeyboard.dll",
)
TRIM_DIRS = ("PySide6/translations",)


def trim_dist() -> None:
    internal = DIST / "_internal"
    if not internal.is_dir():
        return
    for name in TRIM_FILES:
        target = internal / name
        if target.exists():
            try:
                target.unlink()
            except OSError:
                print(f"[警告] 删不掉 {name}，跳过")
    for name in TRIM_DIRS:
        target = internal / name
        if not target.is_dir():
            continue
        try:
            shutil.rmtree(target)
        except OSError:
            # 有些环境禁止批量删除（安全软件 / 策略），改名移出包外等效于剔除
            try:
                target.rename(target.with_name(f"{target.name}.removed"))
                print(f"[清理] {name} 删不掉，已改名移出包外")
            except OSError:
                print(f"[警告] 删不掉 {name}，跳过")


def fill_dist() -> None:
    config_dir = DIST / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    for name in CONFIG_TEMPLATES:
        source = ROOT / "config" / name
        if source.is_file():
            shutil.copy2(source, config_dir / name)
        else:
            print(f"[警告] 缺少模板 {name}，跳过")

    (DIST / "data").mkdir(exist_ok=True)
    (DIST / "logs").mkdir(exist_ok=True)
    (DIST / "README-使用说明.txt").write_text(README_TEXT, encoding="utf-8")
    shutil.copy2(ICON, DIST / "app.ico")

    # 凭据文件绝不能进包；万一复制进来要立刻报警
    for forbidden in ("appid.txt", "secret.txt", "deepseek_api.txt"):
        if (config_dir / forbidden).exists():
            (config_dir / forbidden).unlink()
            print(f"[清理] 已移除凭据 {forbidden}")


def report() -> None:
    total = sum(item.stat().st_size for item in DIST.rglob("*") if item.is_file())
    print()
    print("[完成] " + str(DIST))
    print(f"[完成] 体积 {total / 1024 / 1024:.1f} MB")
    print("[完成] 双击 QQBot.exe 启动；config/ 里是模板，第一次运行自己填凭据")


def main() -> int:
    check_environment()
    prepare()
    run_pyinstaller()
    trim_dist()
    fill_dist()
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
