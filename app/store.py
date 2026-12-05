"""配置读写：凭据、人设、功能开关。

凭据沿用项目原来的约定（config/*.txt 各一行），不另起炉灶，
这样命令行直接跑 official_bot.py 时读到的还是同一份配置。
开关是环境变量，存在 config/console.json 里，启动子进程时转成 env 传下去。

开关清单本身不在这个文件里维护 —— 它和机器人共用 ``qqbot/switches.py``，
那边加一行，配置页就多一个开关，子进程也多一个环境变量。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from qqbot.switches import FEATURES as _FEATURES
from qqbot.switches import grouped as _grouped_features

from . import paths

# (键, 界面文案, 环境变量, 说明, 默认值)
SETTING_ITEMS: list[tuple[str, str, str, str, bool]] = [
    (item.key, item.label, item.env, item.hint, item.default)
    for item in _FEATURES
]

# 配置页按组渲染：[(组名, [(键, 文案, 环境变量, 说明, 默认值), …]), …]
SETTING_GROUPS: list[tuple[str, list[tuple[str, str, str, str, bool]]]] = [
    (group, [(item.key, item.label, item.env, item.hint, item.default)
             for item in items])
    for group, items in _grouped_features()
]

_ENV_BY_KEY = {key: env for key, _label, env, _help, _default in SETTING_ITEMS}
_DEFAULT_SETTINGS = {key: default for key, _l, _e, _h, default in SETTING_ITEMS}

CREDENTIAL_FILES = {
    "appid": "appid.txt",
    "secret": "secret.txt",
    "deepseek": "deepseek_api.txt",
}


# --------------------------------------------------------------------------
# 凭据
# --------------------------------------------------------------------------


def _resolve(name: str) -> Path:
    """和 qqbot/config.py 的 config_file() 一个逻辑：config/ 优先，其次 data/。"""
    preferred = paths.CONFIG_DIR / name
    if preferred.exists():
        return preferred
    legacy = paths.DATA_DIR / name
    if legacy.exists():
        return legacy
    return preferred


def read_text(name: str) -> str:
    path = _resolve(name)
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def write_text(name: str, value: str) -> None:
    path = _resolve(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.strip() + "\n", encoding="utf-8")


def read_credential(kind: str) -> str:
    return read_text(CREDENTIAL_FILES[kind])


def write_credential(kind: str, value: str) -> None:
    write_text(CREDENTIAL_FILES[kind], value)


def has_credentials() -> bool:
    return bool(read_credential("appid") and read_credential("secret"))


# --------------------------------------------------------------------------
# 人设
# --------------------------------------------------------------------------


def read_persona() -> str:
    path = _resolve("persona.txt")
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def write_persona(text: str) -> None:
    path = _resolve("persona.txt")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# 功能开关
# --------------------------------------------------------------------------


def load_settings() -> dict[str, bool]:
    values = dict(_DEFAULT_SETTINGS)
    try:
        raw = json.loads(paths.SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return values
    if isinstance(raw, dict):
        for key in values:
            if isinstance(raw.get(key), bool):
                values[key] = raw[key]
    return values


def save_settings(values: dict[str, bool]) -> None:
    data = {key: bool(values.get(key, _DEFAULT_SETTINGS[key])) for key in _DEFAULT_SETTINGS}
    paths.SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.SETTINGS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def settings_env(values: dict[str, bool]) -> dict[str, str]:
    return {
        env: ("1" if values.get(key, _DEFAULT_SETTINGS[key]) else "0")
        for key, env in _ENV_BY_KEY.items()
    }


# --------------------------------------------------------------------------
# 小工具
# --------------------------------------------------------------------------


def mask(value: str) -> str:
    value = value.strip()
    if not value:
        return "未填写"
    if len(value) <= 8:
        return value[0] + "*" * (len(value) - 1)
    return value[:4] + "****" + value[-4:]


def probe_deepseek(key: str, timeout: float = 8.0) -> tuple[bool, str]:
    """查余额顺便验 key，比发一条对话便宜。调用方负责放到线程里。"""
    key = key.strip()
    if not key:
        return False, "没有填写 API key"
    request = urllib.request.Request(
        "https://api.deepseek.com/user/balance",
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as error:
        if error.code == 401:
            return False, "key 无效（401）"
        return False, f"接口返回 {error.code}"
    except Exception as error:  # noqa: BLE001 - 网络问题都归一类
        return False, f"连不上：{type(error).__name__}"
    infos = payload.get("balance_infos") or []
    if not infos:
        return True, "key 可用"
    info = infos[0]
    symbol = "¥" if info.get("currency") == "CNY" else "$"
    return True, f"key 可用，余额 {symbol}{info.get('total_balance', '?')}"
