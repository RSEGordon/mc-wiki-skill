"""mc_wiki：群聊里查 MC 资料的只读通道。

为什么不直接给 read_file —— 群聊那边一有通用读文件能力，`.env`、config、日志
全都在射程里。这里只认 MC 目录下那两棵（Wiki pages / 反编译源码），只读，
越界一律拒绝，返回也只是文本。

2026-10-31 老大要求：MC 回答能引用 wiki 原文或源码，看起来更专业。
"""
import sys as _sys
from pathlib import Path as _Path

# 工具的返回值包装是七个插件共用的，只留一份在 ~/.hermes/lib/tool_result_text.py。
# 2026-11-03 之前每个插件各抄一份，修一份漏五份，三个插件一直在崩。
_LIB = _Path(__file__).resolve().parents[2] / "lib"
if str(_LIB) not in _sys.path:
    _sys.path.insert(0, str(_LIB))
from tool_result_text import as_text as _as_text  # noqa: E402

import json
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

BIN = Path.home() / ".hermes" / "bin"
if str(BIN) not in sys.path:
    sys.path.insert(0, str(BIN))


def _tool_mc_wiki(args=None, **_kwargs):
    args = args or {}
    mode = str(args.get("mode") or "wiki_search").strip()
    query = str(args.get("query") or "").strip()
    page = str(args.get("page") or "").strip()
    focus = str(args.get("focus") or "").strip()
    try:
        limit = int(args.get("limit") or 6)
    except (TypeError, ValueError):
        limit = 6

    try:
        from mc_wiki_lookup import lookup
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "error": f"查询器加载失败: {exc}"}

    result = lookup(mode=mode, query=query, page=page, limit=limit, focus=focus)
    if not result.get("success"):
        return result

    logger.info(
        "mc-wiki：mode=%s query=%r page=%r focus=%r 回了 %d 字",
        mode, query[:30], page[:30], focus[:20], len(result.get("text") or ""),
    )
    return result


SCHEMA = {
    "type": "object",
    "properties": {
        "mode": {
            "type": "string",
            "enum": ["announce", "wiki_search", "wiki_read", "source", "techmc", "library", "skill", "help"],
            "description": (
                "announce：版本更新公告（中文玩家向公告，不带 query 列出有哪些版本）；"
                "wiki_search：按关键词找 Wiki 页面（不确定页名时先用它）；"
                "wiki_read：读某一页的原文；"
                "source：在反编译源码里搜类名或方法名；"
                "techmc：搜 TechMC 原文技术文档，**Wiki 翻完之后才走这一层**。"
                "它讲「为什么这么算、机器怎么搭」——方块更新顺序、计划刻、微时序、锁存与延迟、"
                "储电体系（水道物流、整流、盒流、全物品排布）。"
                "wiki 只有一句话甚至根本没这页的时候用它；query 直接写问题本身，不用挑词也不用换英文；"
                "library：搜**自己攒的建筑库和红石库**（社区教程 + wiki 摘编的原创文章，18 类红石 + 11 类建筑）。"
                "官方 Wiki 没有「中式屋顶怎么搭」「零刻脉冲还能用吗」「史莱姆农场为什么不出货」这种页面，"
                "建筑和红石机器、电路类的问题直接搜这里；"
                "skill：读完整的查证流程。**任何 MC 技术问题，回答前先调一次 skill 看该走哪层**；"
                "wiki_search 搜不到、wiki_read 拿到的页只有一两句话，就转 techmc 或者换个词再来一次，"
                "不许凭印象直接答、也不许说「wiki 里没有」却没真查过；"
                "help：列出所有 mode 和该走的顺序。"
            ),
        },
        "query": {
            "type": "string",
            "description": (
                "关键词。中文也可以，服务端会自动翻成英文页名"
                "（随机刻 → Random Tick、铁砧 → Anvil）。"
                "source 模式给类名或方法名，比如 randomTick、CropBlock。"
                "techmc 模式给技术问题本身，比如「中继器 锁存」。"
            ),
        },
        "page": {
            "type": "string",
            "description": "wiki_read 模式的页面名，比如 Random Tick",
        },
        "limit": {
            "type": "integer",
            "description": "wiki_search 最多列几页，默认 6",
        },
        "focus": {
            "type": "string",
            "description": (
                "wiki_read 可选。页面很长时告诉我要哪一段，只回相关段落。"
                "中文就行，比如「生成 高度」「掉落」「音效」。"
                "问「能不能在某个高度做」这类问题，用它把生成条件那段抠出来。"
            ),
        },
    },
    "required": ["mode"],
}


# _as_text 已挪到 ~/.hermes/lib/tool_result_text.py，全插件共用（见文件顶部 import）


def register(ctx) -> None:
    ctx.register_tool(
        name="mc_wiki",
        toolset="mc_wiki",
        schema=SCHEMA,
        handler=_as_text(_tool_mc_wiki),
        description=(
            "查 Minecraft 本地资料：Wiki 原文、反编译源码、TechMC 技术文档。"
            "**群里答 MC 问题，先查再答**：涉及数值、生成条件、掉落、机制、版本差异的，"
            "回答前至少调一次（不确定顺序就先 mode=\"skill\"）。"
            "查不到就说查不到，别拿印象当结论；"
            "社区建筑（刷怪塔、全物品、红石机器）和红石电路的做法，走 mode=\"library\" 搜本地建筑库 / 红石库，"
            "那里面是照社区教程和官方 wiki 整理的原创文章，比 web_search 稳。"
        ),
        emoji="📖",
    )
    logger.info("mc-wiki：工具已注册")
