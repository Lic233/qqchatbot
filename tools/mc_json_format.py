"""把弗一把的两份题库 JSON 重新排成「一条题目 6 行」的紧凑格式。

只做排版，不改内容：读进来、按固定字段顺序写回去，方便 git diff 看改了什么。
改完题库跑一下这个，再跑 ``python tools/mc_guess_check.py`` 验一遍就行。
"""
from __future__ import annotations

import json
from pathlib import Path

BANKS = ("config/mc_guess_easy.json", "config/mc_guess_hard.json")

EASY_COMMENT = (
    "弗一把 · 简单模式题库（Java 1.20.2 截止）。改题只动这里；"
    "colored=true 会自动补 16 色别名；weight 是抽题权重（默认 1，越大越容易抽到）；"
    "crafted_from 是合成它的材料，crafts_into 是它能合成的东西。")
HARD_COMMENT = (
    "弗一把 · 困难模式新增题库（1.20.5 ~ 26.3），"
    "另外补了简单题库漏收的老物品（去皮原木 / 珊瑚 / 幽匿 / 唱片……）。"
    "与简单题库合并使用；同一个东西只收一条，变体写成 aliases；"
    "weight 是抽题权重（默认 1，越大越容易抽到）；"
    "crafted_from 是合成它的材料，crafts_into 是它能合成的东西。")


def j(value) -> str:
    """JSON 片段，中文不转义。"""
    return json.dumps(value, ensure_ascii=False)


def dump(payload: dict) -> str:
    out = ["{"]
    for key in [k for k in payload if k != "items"]:
        value = payload[key]
        if isinstance(value, dict):
            out.append(f"  {j(key)}: {{")
            pairs = list(value.items())
            for index, (k, v) in enumerate(pairs):
                comma = "," if index < len(pairs) - 1 else ""
                out.append(f"    {j(k)}: {j(v)}{comma}")
            out.append("  },")
        else:
            out.append(f"  {j(key)}: {j(value)},")
    out.append('  "items": [')
    items = payload["items"]
    for index, item in enumerate(items):
        comma = "," if index < len(items) - 1 else ""
        out.append("    {")
        out.append(
            f'      "name": {j(item["name"])}, "version": {j(item["version"])}, '
            f'"type": {j(item["type"])},')
        out.append(f'      "tags": {j(item["tags"])}, "world": {j(item["world"])},')
        out.append(f'      "note": {j(item.get("note", ""))},')
        tail = f'      "aliases": {j(item.get("aliases", []))}'
        if item.get("colored"):
            tail += ', "colored": true'
        tail += f', "weight": {j(item.get("weight", 1))}'
        out.append(tail + ",")
        out.append(
            f'      "crafted_from": {j(item.get("crafted_from", []))}, '
            f'"crafts_into": {j(item.get("crafts_into", []))}')
        out.append("    }" + comma)
    out.append("  ]")
    out.append("}")
    return "\n".join(out) + "\n"


def main() -> int:
    for name in BANKS:
        path = Path(name)
        payload = json.loads(path.read_text(encoding="utf-8"))
        for item in payload["items"]:
            item.setdefault("weight", 1)
        payload["_comment"] = (EASY_COMMENT if name.endswith("easy.json")
                               else HARD_COMMENT)
        path.write_text(dump(payload), encoding="utf-8")
        print(f"{name} · {len(payload['items'])} 条 · "
              f"{len(path.read_text(encoding='utf-8').splitlines())} 行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
