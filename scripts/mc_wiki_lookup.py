#!/usr/bin/env python3
"""MC 资料查询：给群聊里的鸽鸽一条能读本地 Wiki / 源码的路。

为什么单独写这么个东西，而不是给它 read_file：
群聊那边一旦有通用读文件能力，就是一大片攻击面（`.env`、配置、日志全在那儿）。
这里只认两个目录，只读，只回文本，越界一律拒绝。

2026-10-31 老大要求：MC 回答要能引用 wiki 原文或源码代码，看起来专业一点。
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

MC_ROOT = Path.home() / "桌面" / "MinecraftFile"
WIKI_DIR = MC_ROOT / "Wiki" / "pages"
# skill 里写明的「中→英」表是 wiki_zh_en_mapping.json（9149 条）。
# 旁边那个 ..._reverse.json 名字骗人，里头的键是**英文**、值是中文。
# 2026-11-04 起译名与页面索引合成一份（build_mc_glossary.py 的产物），
# 旧的 wiki_zh_en_mapping.json 只作为没有新文件时的兜底。
GLOSSARY = MC_ROOT / "mc_glossary_official.json"
ZH_EN_MAP = MC_ROOT / "wiki_zh_en_mapping.json"
# 群聊速查第一优先：玩家向公告产物（skill 2026-10-28 定的顺序）
ANNOUNCE_DIR = MC_ROOT / "MC" / "版本更新公告"

# 源码目录候选，按新到旧。第一个存在的就用它。
#
# 2026-12-03：这三条写死之后，源码层一直只翻 26_3_rc_3，而机器上早就有
# src_26_4-snapshot-10 / src_26_4-pre-3 / src_26_3 了。问 26.4 的机制，
# 拿 26.3 的源码作答等于用旧证据说新版本。改成先按名字排出最新的那个，
# 这里只留兜底顺序。
SRC_CANDIDATES = (
    "src_26_3_rc_3/src_decompiled",
    "src_26.2",
    "src_1.21.1",
)


def _src_version_key(name: str):
    """把 src_26_4-snapshot-10 这种目录名排成可比的大小。

    stage 权重：snapshot < pre < rc < release，同一 major.minor 里
    越靠后越接近正式版；release 没有编号，当作 (4, 0)。
    """
    import re as _re_v
    m = _re_v.search(r"src_(\d+)[._](\d+)(?:[_\-.](snapshot|pre|rc)[_\-]?(\d+))?", name)
    if not m:
        return (0, 0, -1, 0)
    major, minor = int(m.group(1)), int(m.group(2))
    stage, num = m.group(3), m.group(4)
    rank = {"snapshot": 1, "pre": 2, "rc": 3}.get(stage or "", 4)
    return (major, minor, rank, int(num) if num else 0)


def _newest_src_roots() -> List[Path]:
    """机器上所有能用的反编译目录，新的在前。

    判「能用」看 `net/minecraft/server/MinecraftServer.java` 在不在，而不是看
    `net/minecraft` 目录存不存在：26_4-pre-3 那次解压只落了一个 java 文件，
    目录结构看着齐全、内容几乎是空的，拿去 grep 永远是零命中，
    比目录不存在更误导人（2026-12-03 就是这么被它坑了一次）。
    """
    found = []
    for child in MC_ROOT.iterdir() if MC_ROOT.is_dir() else []:
        if not child.is_dir() or not child.name.startswith("src_"):
            continue
        for sub in ("src_decompiled", ""):
            cand = child / sub if sub else child
            entry = cand / "net" / "minecraft" / "server" / "MinecraftServer.java"
            if not entry.is_file():
                continue
            # 光有 MinecraftServer.java 不算能用：26_4 那棵树只解出 2896 个类，
            # Block.java 都不在里面，却按版本号排在最前，一 grep 就零命中
            # （2026-12-14 戈登问红石粉源码时踩到）。至少得是像样的完整树。
            try:
                java_files = sum(1 for _ in (cand / "net").rglob("*.java"))
            except OSError:
                continue
            if java_files < 3000:
                continue
            found.append((_src_version_key(child.name), cand))
            break
    found.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in found]

MAX_CHARS = 6000          # 单次返回总量，群聊里塞太多会把上下文撑爆
MAX_PAGE_CHARS = 5200     # 结构页（生成/掉落/音效表）2600 字根本不够
MAX_SRC_HITS = 3
MAX_SRC_LINES = 26


def _fail(msg: str) -> Dict[str, Any]:
    return {"success": False, "error": msg}


# 手工补几组映射表里没有、但群里天天出现的词。
# 表本身是「英文页名 -> 中文」，而且只收 5804 条，随机刻这类常用词反而缺。
_ZH_EXTRA = {
    "随机刻": "Random Tick",
    "刻": "Tick",
    "游戏刻": "Tick",
    "懒加载": "Chunk",
    "弱加载": "Chunk",
    "强加载": "Chunk",
    "区块加载": "Chunk",
    "刷怪": "Spawn",
    "刷怪塔": "Tutorials/Mob farm",
    "经验修补": "Mending",
    "下界合金": "Netherite",
    "附魔": "Enchanting",
    "铁砧": "Anvil",
    "漏斗": "Hopper",
    "中继器": "Redstone Repeater",
    "比较器": "Redstone Comparator",
    "活塞": "Piston",
    "观察者": "Observer",
    "末影珍珠": "Ender Pearl",
    "鞘翅": "Elytra",
}


def _load_zh_map() -> Dict[str, str]:
    """中文名 → 英文 Wiki 页名。

    坑：``wiki_zh_en_mapping_reverse.json`` 名字叫 reverse，里头其实是
    **英文页名 -> 中文**（``"Chunk": "区块"``）。要按中文查就得自己翻过来。
    """
    out: Dict[str, str] = {}
    # 优先新的合并文件（wiki_index 段就是「中文 → 英文页名」）
    try:
        blob = json.loads(GLOSSARY.read_text(encoding="utf-8"))
        for zh, en in (blob.get("wiki_index") or {}).items():
            if isinstance(en, str) and en.strip() and isinstance(zh, str) and zh.strip():
                out[zh.strip().lower()] = en.strip()
        # 官方译名反推补漏（英文名 → 中文名 反过来）
        for en, zh in (blob.get("terms") or {}).items():
            if isinstance(en, str) and isinstance(zh, str) and zh.strip():
                out.setdefault(zh.strip().lower(), en.strip())
    except Exception:
        out = {}
    # 新文件不在或读失败，退回旧表
    if not out:
        try:
            raw = json.loads(ZH_EN_MAP.read_text(encoding="utf-8"))
        except Exception:
            raw = {}
        for zh, en in (raw or {}).items():
            val = en.get("en_page") if isinstance(en, dict) else en
            if isinstance(val, str) and val.strip() and isinstance(zh, str) and zh.strip():
                out[zh.strip().lower()] = val.strip()
    # 表里缺的常用词手工补（随机刻这类两个表都没收）
    out.update({k.lower(): v for k, v in _ZH_EXTRA.items()})
    return out


# 玩家嘴里的叫法和官方页名对不上的高频几个。官方叫「沼泽小屋」，群里一律说「女巫小屋」，
# 映射表里只有官方名，于是搜不到就直接失败（2026-12-05 群里实际卡住的那次）。
_ZH_ALIAS = {
    "女巫小屋": "Swamp Hut",
    "女巫房": "Swamp Hut",
    "女巫沼泽屋": "Swamp Hut",
    "女巫塔": "Swamp Hut",
    "海底神殿": "Ocean Monument",
    "林地府邸": "Woodland Mansion",
}

# 别名里出现这些词时可以整体替换再查一次（女巫小屋 ↔ 沼泽小屋）
_ZH_SYNONYM = {"女巫": "沼泽", "沼泽": "女巫"}


def _map_zh_candidates(raw: str) -> List[str]:
    """中文查询的多路候选：整串 → 别名 → 子串 → 同义词替换。

    原来的实现只拿整串查一次表，查不到就返回「换成英文再搜」，模型手上没有表，
    只能凭印象答。这里把能想到的路子都试一遍，仍然没有才认输。
    """
    zh = _load_zh_map()
    low = str(raw or "").strip().lower()
    out: List[str] = []

    def add(v: str) -> None:
        v = str(v or "").strip()
        if v and v not in out:
            out.append(v)

    add(zh.get(low))
    add(_ZH_ALIAS.get(low))
    for a, b in _ZH_SYNONYM.items():
        if a in low:
            sub = low.replace(a, b)
            add(zh.get(sub))
            add(_ZH_ALIAS.get(sub))
    if not out and len(low) >= 2:
        for size in range(len(low) - 1, 1, -1):
            for i in range(0, len(low) - size + 1):
                add(zh.get(low[i:i + size]))
            if out:
                break
    return out


def _clean_wiki(text: str) -> str:
    """把 MediaWiki 标记洗成人话。

    注意：**不清 `{{...}}`**。配方、护甲值、采集等级这些数据全在模板里，
    清掉等于把要引用的东西删了 —— 那正是我们要引的原文。
    """
    text = re.sub(r"\[\[[^\]|]*\|([^\]]+)\]\]", r"\1", text)   # [[a|b]] -> b
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)            # [[a]]   -> a
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"<[^>]{1,40}>", "", text)                    # 零星 html 标签
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _resolve_page(query: str) -> Optional[Path]:
    """把用户/模型给的词变成一页 Wiki 文件。"""
    if not WIKI_DIR.is_dir():
        return None
    raw = str(query or "").strip()
    if not raw:
        return None

    # 1) 中文先过映射表
    zh = _load_zh_map()
    mapped = zh.get(raw.lower())

    # 2) 直接把文件名当页面名。先按原样精确试，再退到忽略大小写。
    #    不能一上来就忽略大小写 —— Wiki 上 "Random tick" 是重定向页、
    #    "Random Tick" 才是正文页，混成一个就永远跳不过去。
    for cand in filter(None, (mapped, raw)):
        exact = WIKI_DIR / f"{str(cand).strip()}.txt"
        if exact.is_file():
            return exact
    names: Dict[str, Path] = {}
    for page in WIKI_DIR.glob("*.txt"):
        key = page.stem.lower()
        # 同名的多个文件，挑名字最"正规"的那个（首字母大写、无多余修饰）
        if key not in names or page.stem == page.stem.title():
            names[key] = page
    for cand in filter(None, (mapped, raw)):
        hit = names.get(str(cand).strip().lower())
        if hit:
            return hit

    # 3) 退一步：页面名包含关键词，取最短的那个（越短通常越是主页面）
    key = str(mapped or raw).strip().lower()
    fuzzy = [p for stem, p in names.items() if key and key in stem]
    if fuzzy:
        return sorted(fuzzy, key=lambda p: len(p.stem))[0]
    return None


def _wiki_search(query: str, limit: int = 6) -> Dict[str, Any]:
    if not WIKI_DIR.is_dir():
        return _fail("本地没有 Wiki 页面目录")
    raw = str(query or "").strip()
    if not raw:
        return _fail("query 是空的")

    names: Dict[str, Path] = {}
    for page in WIKI_DIR.glob("*.txt"):
        key = page.stem.lower()
        if key not in names or page.stem == page.stem.title():
            names[key] = page

    # 候选：整串先试，再试映射/别名/子串
    cands = [raw] + _map_zh_candidates(raw)
    hits: List[Path] = []
    used = raw
    for cand in cands:
        key = str(cand).strip().lower()
        if not key:
            continue
        found = [p for stem, p in names.items() if key in stem]
        if found:
            hits = found
            used = cand
            break
    hits.sort(key=lambda p: (len(p.stem), p.stem.lower()))

    if not hits:
        return _fail(
            f"Wiki 里没有跟「{raw}」对得上的页面（中英文都没命中）。"
            f"这条要么不是原版机制（社区建筑、整合包、模组），换 web_search；"
            f"要么是深层机制（时序、更新顺序、储电），换 mode=\"techmc\"。"
            f"如果确定是原版内容，再给我一个更接近官方叫法的词试一次。"
        )

    lines = [f"Wiki 里跟「{raw}」有关的页面（按「{used}」搜的）："]
    for p in hits[:limit]:
        try:
            body = _clean_wiki(p.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            body = ""
        flat = " ".join(body.split())
        red = _REDIRECT_RE.match(flat or "")
        if red:
            target = red.group(1).strip()
            lines.append(f"· {p.stem} —— 这是重定向页，真页名是「{target}」，读它")
        else:
            lines.append(f"· {p.stem} —— {flat[:110]}")
    lines.append("")
    lines.append('要原文就调 mc_wiki(mode="wiki_read", page="页面名")；页面很长时可以带 focus 只取相关段落。')
    return {"success": True, "text": "\n".join(lines)[:MAX_CHARS], "count": len(hits)}


def _excerpt(body: str, focus: str, budget: int) -> str:
    """按关键词取相关段落，不是傻切前 N 字。

    结构页的生成条件、掉落表、音效表都在后面，硬截断等于查到了也白查
    （2026-12-05：Swamp Hut 全文 8364 字，生成高度那段正好落在 2600 之后）。
    """
    # 群里用中文问，页面却是英文的：中文关键词在英文页里一个都命中不了，
    # 结果等于没带 focus（2026-12-05 实测：「生成 高度」在 Swamp Hut 页零命中）。
    _ZH2EN = {
        "生成": ("generation", "generate", "spawn"),
        "高度": ("height", "y-level", "y level", "altitude", "elevation"),
        "掉落": ("drops", "loot", "drops"),
        "音效": ("sound", "sounds"),
        "合成": ("crafting", "recipe"),
        "用途": ("usage", "uses"),
        "刷怪": ("spawn",),
        "刷新": ("spawn",),
        "结构": ("structure",),
        "历史": ("history",),
        "获得": ("obtaining", "loot"),
        "变种": ("variants", "variant"),
        "数据值": ("data values", "block data"),
    }
    toks = [t for t in re.split(r"[\s,，、/]+", str(focus or "").strip()) if t]
    for t in list(toks):
        toks.extend(_ZH2EN.get(t, ()))
    if not toks:
        return body[:budget]
    lines = body.split("\n")
    hit_idx = [i for i, ln in enumerate(lines) if any(t.lower() in ln.lower() for t in toks)]
    if not hit_idx:
        return body[:budget]
    picked: List[int] = []
    for i in hit_idx:
        for j in range(max(0, i - 2), min(len(lines), i + 4)):
            if j not in picked:
                picked.append(j)
    picked.sort()
    out: List[str] = []
    size = 0
    last = -1
    for i in picked:
        if size >= budget:
            break
        if last >= 0 and i > last + 1:
            out.append("……")
        chunk = lines[i]
        out.append(chunk)
        size += len(chunk) + 1
        last = i
    head = f"〔按「{focus}」取的段落，共命中 {len(hit_idx)} 处〕"
    return head + "\n" + "\n".join(out)


_REDIRECT_RE = re.compile(r"^#+\s*REDIRECT\s*\[{0,2}([^\]\n|{}]+)", re.I)


def _content_fallback(stem: str, budget: int = 2000) -> str:
    """页面文件是空的（本地约三成如此），就去全文索引里按标题捞那段。

    2026-12-14 戈登核过：Redstone Dust、Bed 这些主页面是 0 字节，正文其实在合并页里。
    返回空串表示全文索引里也没找到。
    """
    path = WIKI_DIR.parent / "wiki_full_content.txt"
    if not path.is_file():
        return ""
    needle = "'''" + stem + "'''"
    chunks: List[str] = []
    keep = 0
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if needle in line:
                    keep = 25
                    chunks.append(line.rstrip())
                    continue
                if keep:
                    chunks.append(line.rstrip())
                    keep -= 1
                    if sum(len(c) for c in chunks) > budget:
                        break
    except OSError:
        return ""
    text = "\n".join(chunks).strip()
    return text[:budget]


def _wiki_read(page: str, focus: str = "") -> Dict[str, Any]:
    path = _resolve_page(page)
    if path is None:
        return _fail(f"没找到 Wiki 页面「{page}」，可以先 wiki_search 找准确的页名")
    try:
        body = _clean_wiki(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception as exc:  # noqa: BLE001
        return _fail(f"读不了这一页: {exc}")

    # Wiki 上大量重定向页（Random tick -> Random Tick），跟一趟再读，
    # 不然模型拿到手就一句 #REDIRECT，等于没查到。
    for _ in range(3):
        hit = _REDIRECT_RE.match(body or "")
        if not hit:
            break
        target = _resolve_page(hit.group(1).strip())
        if target is None or target == path:
            break
        try:
            body = _clean_wiki(target.read_text(encoding="utf-8", errors="ignore"))
            path = target
        except Exception:
            break

    if not body:
        # 空页不直接认输：本地三成文件是空的，正文常常在合并页/全文索引里。
        fb = _content_fallback(path.stem)
        if fb:
            return {
                "success": True,
                "text": f"〔Wiki · {path.stem}（本页文件为空，以下是全文索引里带这一条的段落）〕\n{fb}",
                "page": path.stem,
                "chars": len(fb),
                "hint": "这页本体没抓到正文，引的时候说「Wiki 全文里提到」，别假装是整页原文。",
            }
        return _fail(f"「{path.stem}」这页是空的，全文索引里也没找到这一条")

    total = len(body)
    # 重定向没跟过去就成了空壳：50 字的 "#REDIRECT X"，模型会当成「Wiki 里是空的」
    if total < 200:
        red = _REDIRECT_RE.match(body or "")
        if red:
            return _fail(
                f"「{path.stem}」只是重定向页，正文在「{red.group(1).strip()}」。"
                f'直接 wiki_read(page="{red.group(1).strip()}")。'
            )
    body = _excerpt(body, focus, MAX_PAGE_CHARS) if focus else body[:MAX_PAGE_CHARS]
    tail = ""
    if total > MAX_PAGE_CHARS:
        tail = (f"\n……（全文 {total} 字，这里只给了一部分。"
                f"要具体某段就再调一次 wiki_read 带 focus，比如 focus=\"生成 高度\"）")
    return {
        "success": True,
        "text": f"〔Wiki · {path.stem}〕\n{body}{tail}",
        "page": path.stem,
        "chars": total,
        "hint": "引用时说清出自哪一页，比如「Wiki 的 Random Tick 页写着……」。",
    }


def _announce(query: str = "") -> Dict[str, Any]:
    """玩家向公告产物。这是 skill 里定的群聊第一优先 —— 中文、已经分好节，
    比翻 Wiki 英文原文更适合在群里说。不给 query 就回版本清单。
    """
    if not ANNOUNCE_DIR.is_dir():
        return _fail("本地没有版本公告产物目录")

    raw = str(query or "").strip()
    if not raw:
        index = ANNOUNCE_DIR / "index.md"
        if not index.is_file():
            return _fail("公告索引 index.md 不在，先跑 mc_announce_index.py")
        body = index.read_text(encoding="utf-8", errors="ignore")
        return {
            "success": True,
            "text": body[:MAX_CHARS],
            "hint": "挑好版本再调 mc_wiki(mode=\"announce\", query=\"26.4-snapshot-4\") 读正文。",
        }

    # 版本号写法一路多认几个：26.4-snapshot-4 / 26.4 snapshot 4 / 26.4snapshot4
    # 中文的词先翻成版本号里的英文：鸽鸽平时说「26.4 快照 8」「预览版」，
    # 直接拿去匹配文件名必然落空（2026-11-22 实测 '26.4 快照 8' 查不到）。
    _norm = raw.lower()
    for _cn, _en in (("快照", "snapshot"), ("预发布", "rc"), ("预览", "pre"),
                     ("候选", "rc"), ("正式版", "release")):
        _norm = _norm.replace(_cn, _en)
    want = re.sub(r"[\s_]+", "-", _norm)
    best: Optional[Path] = None
    for md in ANNOUNCE_DIR.glob("*_玩家向公告.md"):
        stem = md.name.replace("_玩家向公告.md", "")
        if re.sub(r"[\s_]+", "-", stem.lower()) == want:
            best = md
            break
    if best is None:
        fuzzy = [m for m in ANNOUNCE_DIR.glob("*_玩家向公告.md") if want in m.name.lower()]
        # 命中多个时不许静默挑一个。2026-11-22 实测 'snapshot 8' 会被「最短文件名
        # 优先」这条规则送到 26.3-snapshot-8，而问的人在说 26.4。宁可把候选列出来
        # 让她补一句，也别给错版本。
        if len(fuzzy) > 1:
            names = sorted(m.name.replace("_玩家向公告.md", "") for m in fuzzy)
            return {
                "success": True,
                "text": f"「{raw}」对上了 {len(names)} 个版本：\n"
                        + "\n".join(f"- {n}" for n in names)
                        + f"\n\n要哪个？把完整版本号带上来再调一次"
                          f"（例如 announce query=\"{names[0]}\"）。",
                "ambiguous": names,
            }
        if fuzzy:
            best = fuzzy[0]

    if best is None:
        # 版本号对不上，就把这个词当关键词去搜公告正文。问「有没有讲战斗的」
        # 「末影龙的修复在哪个版本」本来就不是按版本号查的。
        kw = raw.strip().lower()
        hits = []
        if len(kw) >= 2:
            for md in sorted(ANNOUNCE_DIR.glob("*_玩家向公告.md")):
                try:
                    body = md.read_text(encoding="utf-8", errors="ignore")
                except Exception:  # noqa: BLE001
                    continue
                idx = body.lower().find(kw)
                if idx >= 0:
                    ver = md.name.replace("_玩家向公告.md", "")
                    seg = body[max(0, idx - 40): idx + 120].replace("\n", " ")
                    hits.append({"version": ver, "snippet": seg})
        if hits:
            lines = [f"「{raw}」按版本号没找到，但在 {len(hits)} 个公告正文里出现了："]
            for h in hits[:6]:
                lines.append(f"- {h['version']}：…{h['snippet']}…")
            if len(hits) > 6:
                lines.append(f"（还有 {len(hits) - 6} 个没列）")
            lines.append("想看哪一版就读它：announce query=\"版本号\"。")
            return {"success": True, "text": "\n".join(lines)[:MAX_CHARS],
                    "matches": hits[:6]}
        return _fail(f"没找到「{raw}」的公告，先调 announce 不给 query 看版本清单")

    try:
        body = best.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception as exc:  # noqa: BLE001
        return _fail(f"读不了公告: {exc}")
    if not body:
        return _fail(f"「{best.stem}」是空的")

    total = len(body)
    body = body[:MAX_PAGE_CHARS]
    tail = "" if total <= MAX_PAGE_CHARS else f"\n……（全文 {total} 字，后面还有）"
    ver = best.name.replace("_玩家向公告.md", "")
    return {
        "success": True,
        "text": f"〔玩家向公告 · {ver}〕\n{body}{tail}",
        "version": ver,
        "chars": total,
        "hint": f"同版本还有 PDF/PNG 可以发附件：MEDIA:{best.with_suffix('.pdf')}",
    }


_SRC_ROOT_CACHE: List[Path] = []


def _src_root() -> Optional[Path]:
    """最新那份反编译源码目录。按目录名排版本，不按写死的名单。"""
    if not _SRC_ROOT_CACHE:
        _SRC_ROOT_CACHE.extend(_newest_src_roots())
    if _SRC_ROOT_CACHE:
        return _SRC_ROOT_CACHE[0]
    for name in SRC_CANDIDATES:
        cand = MC_ROOT / name
        if cand.is_dir():
            return cand
    return None


def _looks_like_version(token: str) -> bool:
    """像版本号就丢掉：26.2 / 26_4 / 1.21.1 / v26.4。

    模型很自然会把「版本 + 类名」写成一个 query（23:14 那次就是「26.2 TimeCommand」），
    而源码这一层是 grep 字面量，带版本号必然零命中，然后它就以为源码里没有。
    与其让它在这里撞死，不如把那半截丢掉只搜类名。
    """
    import re as _re_ver
    return bool(_re_ver.fullmatch(r"v?\d+(?:[._]\d+){0,2}", token.strip(), flags=_re_ver.I))


def _source(query: str) -> Dict[str, Any]:
    roots = _newest_src_roots()
    if not roots:
        return _fail("本地没有反编译源码目录")
    root = roots[0]
    raw = str(query or "").strip()
    if not raw or len(raw) > 80:
        return _fail("query 是空的或者太长（给类名 / 方法名就行）")

    import re as _re_tok
    tokens = [t for t in _re_tok.split(r"[\s,，、/|]+", raw) if t]
    kept = [t for t in tokens if not _looks_like_version(t)]
    dropped = [t for t in tokens if _looks_like_version(t)]
    search_tokens = kept or tokens

    # 先按文件名找类，再退到内容 grep。两种都限在源码目录内。
    # 多个词时逐个试：源码里同时出现两个词的描述很少，硬拼成一条必然零命中。
    out = ""
    used = search_tokens[0]
    for tok in search_tokens:
        for cand_root in roots:
            try:
                proc = subprocess.run(
                    ["grep", "-rn", "--include=*.java", "-I", "-m", str(MAX_SRC_LINES),
                     "--", tok, str(cand_root)],
                    capture_output=True, timeout=25, check=False,
                )
            except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
                return _fail(f"搜源码失败: {exc}")
            out = (proc.stdout or b"").decode("utf-8", errors="ignore")
            if out.strip():
                used = tok
                root = cand_root
                break
        if out.strip():
            break

    if not out.strip():
        hint = f"源码里没搜到「{raw}」，换个类名或方法名试试"
        if dropped:
            hint += f"（「{'、'.join(dropped)}」看着像版本号，源码这层是 grep 字面量，版本号拼进来必然零命中，只给类名/方法名）"
        return _fail(hint)

    # 按文件分组，每个文件最多留几行，别把整个 match 都倒出来
    blocks: Dict[str, List[str]] = {}
    for line in out.splitlines():
        if ":" not in line:
            continue
        parts = line.split(":", 2)
        if len(parts) < 3:
            continue
        fpath, lno, code = parts[0], parts[1], parts[2]
        if len(blocks) >= MAX_SRC_HITS and fpath not in blocks:
            continue
        blocks.setdefault(fpath, [])
        if len(blocks[fpath]) < 8:
            blocks[fpath].append(f"{lno}: {code.strip()[:160]}")

    ver = root.parent.name if root.name == "src_decompiled" else root.name
    lines = [f"〔源码 · {ver}〕搜的是「{used}」"]
    if dropped:
        lines[0] += f"（已忽略 {'、'.join(dropped)}：源码这层按字面量 grep，版本号不参与）"
    for fpath, body in list(blocks.items())[:MAX_SRC_HITS]:
        rel = fpath.replace(str(root) + "/", "")
        lines.append(f"\n{rel}")
        lines.extend(f"  {b}" for b in body)
    lines.append("\n引用时说清是哪个版本的哪个类，比如「1.21.1 的 CropBlock 里……」。")
    return {"success": True, "text": "\n".join(lines)[:MAX_CHARS], "version": ver}


def _skill() -> Dict[str, Any]:
    """把 minecraft-wiki skill 的查证流程原样交出去。

    为什么不复制一份进插件：流程随时会改，复制两份必然有一天对不上。
    这里直接读 skill 的 SKILL.md，改了立刻生效，群里和我 CLI 里用的是同一份。

    2026-11-22 加：之前群里只给了 wiki_search 一个 mode，她碰到
    「红石中继器被锁的时序」这种 wiki 只有一句话的问题，搜两次搜不到，
    就只剩「凭记忆推 + 打免责」这一条路；而 TechMC 那份《刻与刻间时序》
    里有权威原文。查不查得到，差别全在走没走完 skill 的那几层。
    """
    path = Path.home() / ".hermes" / "skills" / "minecraft-wiki" / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        return _fail(f"读不到 skill 说明（{exc}）")
    return {
        "success": True,
        "text": ("〔minecraft-wiki skill · 查证流程〕\n" + text)[:12000],
        "count": len(text),
    }


def _techmc(query: str, limit: int = 4) -> Dict[str, Any]:
    """搜 TechMC 的中文技术文档（生电、方块更新、微时序那套）。

    这块是 wiki 补不上的地方：wiki 讲「是什么」，TechMC 讲「为什么是这么算的」。
    中继器锁定的时序、计划刻、方块更新顺序这类问题，答案在这个库里。

    2026-11-22 第二版改了两处，都是实测出来的：
      ① 原来按整篇词频排序、再从最频繁那个词首次出现的位置截——问「漏斗上铺水道
         多久挡一次水」，返回的却是文件开头那段 frontmatter 和第一句，答案（「每隔
         5 格就挡一次水」）在几千字之外。改成**按段落打分**，谁同时命中最多词就取谁。
      ② frontmatter 里的 slug/title/source 也会命中，把它当正文参与打分就会一直
         把文件顶到第一位。切段落时先剥掉开头的 --- 块。
    """
    kw = str(query or "").strip()
    if not kw:
        return _fail("query 是空的")
    root = MC_ROOT / "TechMC"
    if not root.is_dir():
        return _fail("本地没有 TechMC 目录")

    # 只搜中文那半边，英文是同一篇的翻译，搜两份等于重复
    files = [p for p in root.rglob("*.zh.md")] or [p for p in root.rglob("*.md")]

    # 2026-11-22 第三版：光按空格拆词对不上中文词序。
    # 「漏斗上铺水道」拆成「漏斗上」「铺水道」，正文写的是「直接铺在漏斗上」，
    # 一个都对不上，整篇被判无命中。改成**再补一层二元组**：
    # 长词拆成相邻两字，「漏斗上」→「漏斗」「斗上」，正文那边也会切出「漏斗」，
    # 至少能接上。虚词直接扔，它们不算命中信号，只会在别的文章里抢先得分。
    _STOP = {'推荐', '什么', '怎么', '为什么', '如何', '可以', '需要', '时候',
             '问题', '东西', '这个', '那个', '一个', '的话', '还是', '不是'}
    # 二元组不能随便切：切片里带虚字的基本都是垃圾。
    # 实测「用什么方块挡水」切出「用什」「么方」，两个词全库只出现在
    # 《方块与方块状态》里，df 低所以权重高（0.72 / 0.38），把真正带「挡水」
    # 的那篇硬压到第二。含这些字的二元组一律不要。
    _FUNC = set('什么怎用的了是在有哪那些把被让给对从向和与或但就也都还很太更最不要会能想说看做吗呢吧啊个一这那他她它们上下里外中')
    raw_terms = [t for t in re.split(r"[\s，。、？！,/]+", kw) if len(t) >= 2][:8]
    terms = []
    for t in raw_terms:
        if t in _STOP:
            continue
        terms.append(t)
        if len(t) >= 3:                       # 长词补二元组，抗词序
            for i in range(len(t) - 1):
                bg = t[i:i + 2]
                if bg in _STOP or bg in terms:
                    continue
                if any(ch in _FUNC for ch in bg):   # 带虚字的碎片不要
                    continue
                terms.append(bg)
    terms = terms[:14]
    if not terms:
        terms = raw_terms or [kw]

    def _strip_fm(t: str) -> str:
        if t.startswith('---'):
            end = t.find('\n---', 3)
            if end > 0:
                return t[end + 4:]
        return t

    # 先读一遍全文，算出每个词的「文档频率」。
    # 没有这一步的话，「方块」这种满书都是的词会盖掉「挡水」这种精确词：
    # 实测问「用什么方块挡水」，讲 BlockState 那篇靠「方块」抢到第一，
    # 而真正讲挡水方块选取的那节被挤掉。IDF 就是给稀有词加权。
    bodies = {}
    for p in files:
        try:
            bodies[p] = _strip_fm(p.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    import math
    df = {}
    for term in terms:
        df[term] = sum(1 for b in bodies.values() if term in b) or 1
    weight = {term: 1.0 / math.log(2 + df[term]) for term in terms}

    scored = []
    for p, body in bodies.items():
        # 整篇有没有命中，先粗筛
        if not any(term in body for term in terms):
            continue
        # 按空行切段，给每段打分：命中词数优先，其次加权词频
        paras = [x.strip() for x in re.split(r"\n\s*\n", body) if x.strip()]
        best_para, best_key = '', (0, 0.0)
        for para in paras:
            uniq = sum(1 for term in terms if term in para)
            freq = sum(para.count(term) * weight[term] for term in terms)
            key = (uniq, freq)
            if key > best_key:
                best_key, best_para = key, para
        if best_key[0] == 0:
            continue
        title = p.stem.replace(".zh", "")
        # 段落得分 + 全文加权覆盖面，一起决定这份文件的排名
        total_w = sum(weight[term] for term in terms if term in body)
        scored.append((total_w, best_key[0], best_key[1], title, best_para))
    if not scored:
        return _fail(f"TechMC 里没搜到跟「{kw}」有关的内容。换个说法，"
                     f"或者试试单个术语（比如「计划刻」「方块更新」「锁存」）。")

    # 排序以 IDF 加权覆盖面为第一键。
    # 原来是「命中词数」优先，结果问「用什么方块挡水」，讲 BlockState 那篇靠
    # 「方块」+「什么」凑够两个词就排第一，真正讲挡水方块选取的那节反而落在后面。
    # 而「挡水」这种词全库只有一篇出现，权重高得多，该它说话。
    scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
    parts = []
    for total_w, uniq, freq, title, para in scored[:limit]:
        snippet = para[:1800].strip()
        parts.append(f"〔TechMC · {title}〕\n{snippet}")
    return {
        "success": True,
        "text": "\n\n".join(parts)[:9000],
        "count": len(scored),
    }


def _library_dirs():
    """建筑库 + 红石库（+ 以后别的 articles 库）。返回 [(名字, 目录)]。"""
    dirs = []
    for name in ("Building", "Redstone"):
        d = MC_ROOT / name / "articles"
        if d.is_dir():
            dirs.append((name, d))
    return dirs


def _library(query: str, limit: int = 4) -> Dict[str, Any]:
    """搜自己攒的建筑库 / 红石库文章。

    2026-12-06 加。这两个库是照社区教程和官方 wiki 摘的原创文章，
    官方 Wiki 里根本没有对应页面（比如「中式建筑做法」「零刻脉冲与更新顺序」），
    以前群里被问到只能靠印象答，或者干脆装傻。有了这个 mode，
    建筑、红石机器、红石电路这些话题能落到具体篇目上。

    打分逻辑跟 _techmc 一致：段落级命中优先，IDF 给稀有词加权。
    """
    kw = str(query or "").strip()
    if not kw:
        return _fail("query 是空的")
    dirs = _library_dirs()
    if not dirs:
        return _fail("本地没有建筑库 / 红石库")

    files = []
    for _name, d in dirs:
        for p in d.rglob("*.md"):
            if p.name.startswith("README"):
                continue
            files.append(p)
    if not files:
        return _fail("建筑库 / 红石库里还没有文章")

    _STOP = {'推荐', '什么', '怎么', '为什么', '如何', '可以', '需要', '时候',
             '问题', '东西', '这个', '那个', '一个', '的话', '还是', '不是'}
    _FUNC = set('什么怎用的了是在有哪那些把被让给对从向和与或但就也都还很太更最不要会能想说看做吗呢吧啊个一这那他她它们上下里外中')
    raw_terms = [t for t in re.split(r"[\s，。、？！,/]+", kw) if len(t) >= 2][:8]
    terms = []
    for t in raw_terms:
        if t in _STOP:
            continue
        terms.append(t)
        if len(t) >= 3:
            for i in range(len(t) - 1):
                bg = t[i:i + 2]
                if bg in _STOP or bg in terms or any(ch in _FUNC for ch in bg):
                    continue
                terms.append(bg)
    terms = terms[:14] or raw_terms or [kw]

    def _strip_fm(t: str) -> str:
        if t.startswith('---'):
            end = t.find('\n---', 3)
            if end > 0:
                return t[end + 4:]
        return t

    bodies = {}
    for p in files:
        try:
            bodies[p] = _strip_fm(p.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    if not bodies:
        return _fail("建筑库 / 红石库读不出内容")

    import math
    df = {t: (sum(1 for b in bodies.values() if t in b) or 1) for t in terms}
    weight = {t: 1.0 / math.log(2 + df[t]) for t in terms}

    scored = []
    for p, body in bodies.items():
        if not any(t in body for t in terms):
            continue
        # 标题行和超短段不能当答案：之前问「活塞门时序」，第一名给回来的
        # 整段就是「# 活塞门与时序结构」这七个字，等于没查到。
        paras = [x.strip() for x in re.split(r"\n\s*\n", body)
                 if len(x.strip()) >= 40 and not x.strip().startswith('#')]
        best_para, best_key = '', (0, 0.0)
        for para in paras:
            uniq = sum(1 for t in terms if t in para)
            freq = sum(para.count(t) * weight[t] for t in terms)
            if (uniq, freq) > best_key:
                best_key, best_para = (uniq, freq), para
        if best_key[0] == 0:
            continue
        total_w = sum(weight[t] for t in terms if t in body)
        # 标题命中额外加分：问「中式屋顶」，标题带「中式」的那篇该排前面
        title = p.stem
        if any(t in title for t in terms):
            total_w += 1.5
        try:
            rel = p.relative_to(MC_ROOT)
        except ValueError:
            rel = p
        scored.append((total_w, best_key[0], best_key[1], title, str(rel), best_para))
    if not scored:
        return _fail(f"建筑库 / 红石库里没搜到跟「{kw}」有关的内容。"
                     f"换个说法，或者试单个术语（比如「屋顶」「活塞门」「史莱姆区块」）。")

    scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
    parts = []
    for total_w, uniq, freq, title, rel, para in scored[:limit]:
        parts.append(f"〔资料库 · {title}（{rel}）〕\n{para[:1600].strip()}")
    return {
        "success": True,
        "text": "\n\n".join(parts)[:9000],
        "count": len(scored),
    }


def _help() -> Dict[str, Any]:
    """有人瞎猜 mode 名的时候，直接把清单摊给它。

    之前她试过 kb_search、help，都得到「不认识的 mode」，
    然后又去试 tool_call，被策略挡回来，一整轮就这么废了。
    """
    return {
        "success": True,
        "text": """〔mc_wiki 能做什么〕

· mode="wiki_search" query="英文页名" —— 搜官方 Wiki 页面，只给页名和摘要。
· mode="wiki_read" page="页名" —— 读那一页的正文。wiki_search 拿到页名之后必须再调这个，
  不然你手里只有一行摘要。
· mode="source" query="类名或方法名" —— 翻反编译的游戏源码。
· mode="announce" query="版本号或关键词" —— 查版本更新公告。
· mode="techmc" query="技术问题" —— 搜 TechMC 原文技术文档，**Wiki 翻完之后才走这一层**。
  这块讲「为什么这么算、机器怎么搭」：方块更新顺序、计划刻、微时序、锁存与延迟，
  还有储电体系（水道物流、整流、盒流、全物品排布）。wiki 只有一句话甚至没这页的时候用它。
  query 直接写问题本身，不用挑词也不用换英文。
· mode="library" query="问题" —— 搜**自己攒的建筑库 / 红石库**（社区教程 + wiki 摘编的原创文章）。
  建筑：轮廓比例、配色选块、屋顶、内饰家具、中式/日式/现代/中世纪/欧式/城堡、地形景观、雕塑、图案花纹、旗帜。
  红石：18 类（基础、组合逻辑、模拟运算、刷怪农场、活塞机构、存储状态机、刻内时序、脉冲时钟、
  感测输入、布线传输、物流仓储、自动加工、作物树场、村民工程、区块加载、版本特性、红石计算机、音乐声光）。
  官方 wiki 没有这些页面，问「中式屋顶怎么搭」「零刻脉冲还能用吗」「史莱姆农场为什么不出货」就搜这里。
· mode="skill" —— 读完整的查证流程，不确定该走哪层的时候先调这个。
· mode="help" —— 就是这一页。

〔顺序〕中文问题先用中文搜；搜不到换英文页名（wiki 页面名几乎都是英文）；
wiki 只有一两句话、或者根本没有这一页时，转 techmc 搜；
建筑、红石机器和电路这类「怎么搭」的问题，wiki 基本没有，直接搜 library；
还不够再看 source，或者直接说没查到。

〔TechMC 原文的局限〕那里的文档图很多，但检索只看文字，不看图。图片在正文里只是一行
markdown 引用，没有信息量。所以文字写清的结论能答，只在图里、正文只写「如下图所示」的答不出来。

不要编 mode 名。上面没有的就是没有。""",
        "count": 7,
    }


def lookup(mode: str = "wiki_search", query: str = "", page: str = "",
           limit: int = 6, focus: str = "") -> Dict[str, Any]:
    """入口。mode: wiki_search / wiki_read / source / announce / skill / techmc / help"""
    mode = str(mode or "wiki_search").strip()
    if mode == "wiki_search":
        return _wiki_search(query, limit=max(1, min(int(limit or 6), 10)))
    if mode == "wiki_read":
        return _wiki_read(page or query, focus=focus)
    if mode == "source":
        return _source(query)
    if mode == "announce":
        return _announce(query)
    if mode == "skill":
        return _skill()
    if mode == "techmc":
        return _techmc(query, limit=max(1, min(int(limit or 4), 8)))
    if mode == "library":
        return _library(query, limit=max(1, min(int(limit or 4), 8)))
    if mode in ("help", "modes", "list"):
        return _help()
    return _fail(f"不认识的 mode：{mode}。可用的有：wiki_search / wiki_read / "
                 f"source / announce / skill / techmc / library / help")
