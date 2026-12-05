"""功能开关清单：一个玩法一个环境变量。

**这份清单是唯一事实来源**：控制台从它生成配置页的开关、`settings_env()`
把开关拼成环境变量传给机器人子进程、`handler` 用 ``enabled()`` / ``feature_of()``
决定某个命令该不该响应。加新玩法只要在这里加一行。

约定：环境变量为空 = 用默认值；``0/false/no/off/关/关闭`` 才算关掉，
其它值一律当开（和 qqbot/config.py 里那些 *ENABLED 的判定保持一致）。
"""
from __future__ import annotations

import os
from typing import NamedTuple

OFF_WORDS = {"0", "false", "no", "off", "关", "关闭", "禁用"}

GROUP_AI = "AI 与聊天"
GROUP_GAME = "娱乐玩法"
GROUP_RUNTIME = "运行"


class Feature(NamedTuple):
    key: str
    label: str
    env: str
    hint: str
    default: bool = True
    group: str = GROUP_GAME
    # 命令的第一个词命中这些前缀就算「属于这个功能」；关掉时用它给一句提示，
    # 免得消息掉进 AI 闲聊或者干脆没反应。留空表示不由前缀判定（比如复读）。
    prefixes: tuple[str, ...] = ()


FEATURES: tuple[Feature, ...] = (
    # ---- AI 与聊天 ----------------------------------------------------
    Feature(
        "ai", "AI 对话", "QQCHATBOT_AI",
        "@机器人 时的闲聊与问答；关掉后只剩固定命令和玩法",
        True, GROUP_AI,
    ),
    Feature(
        "search", "联网搜索", "QQCHATBOT_SEARCH",
        "@机器人 时模型可以自己决定要不要查网（按成功请求计费）",
        True, GROUP_AI,
    ),
    Feature(
        "vision", "看图", "QQCHATBOT_VISION",
        "@机器人 发图片，让它看图说话",
        True, GROUP_AI,
    ),
    Feature(
        "video", "B站视频总结", "QQCHATBOT_VIDEO",
        "发 B 站视频链接，取 AI 文稿再总结",
        True, GROUP_AI,
    ),
    Feature(
        "voice", "语音条", "QQCHATBOT_VOICE",
        "「语音：xxx」把内容念成语音条",
        True, GROUP_AI,
    ),
    Feature(
        "lyrics", "歌词接龙", "QQCHATBOT_LYRIC",
        "以 ~ 结尾的消息自动接下一句歌词",
        True, GROUP_AI,
    ),
    Feature(
        "memory", "长期记忆", "QQCHATBOT_MEMORY_BANK",
        "模型把「以后用得上」的事实记进记忆库，下次对话带上",
        True, GROUP_AI,
    ),
    Feature(
        "repeat", "跟话复读", "QQCHATBOT_REPEAT",
        "群里同一句话刷屏时跟着复读一句",
        True, GROUP_AI,
    ),
    # ---- 娱乐玩法 -----------------------------------------------------
    Feature(
        "cards", "抽卡开箱", "QQCHATBOT_CARDS",
        "抽卡 / 开箱 / 十连 / 库存，银币与卡池都在这套里",
        True, GROUP_GAME,
        ("抽卡", "开箱", "十连开箱", "查看库存", "查看全部库存"),
    ),
    Feature(
        "checkin", "打卡签到", "QQCHATBOT_CHECKIN",
        "「打卡」记次数，「签到」领银币并清空今日抽卡",
        True, GROUP_GAME,
        ("打卡", "签到"),
    ),
    Feature(
        "wife", "老婆图", "QQCHATBOT_WIFE",
        "随机猫娘 / 今日猫娘 / 随机老婆，以及保存新图",
        True, GROUP_GAME,
        ("随机猫娘", "今日猫娘", "随机老婆", "保存老婆"),
    ),
    Feature(
        "diaotu", "吊图库", "QQCHATBOT_DIAOTU",
        "保存吊图 / 发送吊图，收图和回图都靠它",
        True, GROUP_GAME,
        ("保存吊图", "发送吊图"),
    ),
    Feature(
        "pet", "宠物", "QQCHATBOT_PET",
        "宠物面板与工作 / 学习 / 吃饭 / 冒险之外的那套动作",
        True, GROUP_GAME,
        ("宠物",),
    ),
    Feature(
        "pet_sword", "宠物冒险", "QQCHATBOT_PET_SWORD",
        "把锻造出来的剑交给宠物去冒险、看剑库",
        True, GROUP_GAME,
        ("宠物 冒险", "剑库"),
    ),
    Feature(
        "forge", "锻造", "QQCHATBOT_FORGE",
        "开炉打剑、淬火、附魔、合金，含排行榜",
        True, GROUP_GAME,
        ("锻造",),
    ),
    Feature(
        "mc_guess", "弗一把", "QQCHATBOT_MC_GUESS",
        "Minecraft 物品猜谜：开局 / 状态 / 榜单 / 认输",
        True, GROUP_GAME,
        ("弗一把",),
    ),
    Feature(
        "roulette", "恶魔轮盘赌", "QQCHATBOT_ROULETTE",
        "单人打大肥鱼、双人对赌；关掉后按钮也一起失效",
        True, GROUP_GAME,
        ("轮盘", "恶魔轮盘", "恶魔轮盘赌"),
    ),
    Feature(
        "cs", "CS2 赛事", "QQCHATBOT_CS",
        "查 5EPlay 的实时赛程与赛果",
        True, GROUP_GAME,
        ("cs赛事", "cs2赛事", "csgo赛事", "赛事", "cs赛果", "赛果"),
    ),
    # ---- 运行 ---------------------------------------------------------
    Feature(
        "keep_awake", "防休眠", "QQCHATBOT_KEEP_AWAKE",
        "机器人运行期间阻止电脑睡眠，屏幕仍然可以关",
        True, GROUP_RUNTIME,
    ),
    Feature(
        "debug", "调试日志", "QQCHATBOT_DEBUG",
        "把收到的原始事件正文也打出来，排查问题时用，日志会明显变多",
        False, GROUP_RUNTIME,
    ),
)

_BY_KEY = {feature.key: feature for feature in FEATURES}
# 前缀长的排前面：不要让「宠物」抢先命中「宠物 冒险」
_BY_PREFIX_LENGTH = tuple(
    sorted(FEATURES, key=lambda f: max((len(p) for p in f.prefixes), default=0),
           reverse=True)
)


def feature(key: str) -> Feature | None:
    return _BY_KEY.get(key)


def enabled(key: str) -> bool:
    """这个功能开着没有。环境变量没设就用清单里的默认值。"""
    item = _BY_KEY.get(key)
    if item is None:
        return True
    raw = os.getenv(item.env, "").strip().lower()
    if not raw:
        return item.default
    return raw not in OFF_WORDS


def feature_of(command: str) -> Feature | None:
    """这条命令属于哪个功能；判断不了就返回 None。

    单字前缀只比第一个词（``"宠物 工作"`` → ``"宠物"``），带空格的前缀
    （``"宠物 冒险"``）按整段比，避免把「冒险岛真好玩」这种闲聊误判成玩法命令。
    """
    text = " ".join((command or "").split()).strip()
    if not text:
        return None
    lowered = text.casefold()
    first = lowered.split(" ", 1)[0]
    for item in _BY_PREFIX_LENGTH:
        for prefix in item.prefixes:
            wanted = prefix.casefold()
            if " " in wanted:
                if lowered == wanted or lowered.startswith(wanted + " "):
                    return item
            elif first == wanted:
                return item
    return None


def grouped() -> list[tuple[str, list[Feature]]]:
    """按分组返回，给控制台渲染用（组内保持清单顺序）。"""
    order = (GROUP_AI, GROUP_GAME, GROUP_RUNTIME)
    result: list[tuple[str, list[Feature]]] = []
    for group in order:
        items = [feature for feature in FEATURES if feature.group == group]
        if items:
            result.append((group, items))
    return result
